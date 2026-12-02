#include "llama.h"
#include "ggml-backend.h"
#include <sys/resource.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cinttypes>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_set>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;

constexpr int32_t kDim = 1024;
constexpr uint32_t kMaxRecipes = 16384;
constexpr int32_t kMaxTokens = 512;
constexpr std::size_t kMaxQueryBytes = 4096;
constexpr llama_token kEndOfText = 151643;
constexpr char kPrefix[] =
    "Instruct: Given a food craving, retrieve recipes that satisfy its ingredients, "
    "preparation and serving requirements.\nQuery: ";

struct Recipe {
    uint32_t id;
    float embedding[kDim];
};

static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__);
static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
static_assert(offsetof(Recipe, embedding) == 4 && sizeof(Recipe) == 4 + 4 * kDim);

struct Hit {
    double score;
    uint32_t id;
};

double elapsed_ms(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

double squared_norm(const float* embedding) {
    double norm = 0;
    for (int32_t i = 0; i < kDim; ++i) {
        const double value = embedding[i];
        norm += value * value;
    }
    return norm;
}

std::vector<Recipe> load_index(const char* path) {
    std::ifstream in(path, std::ios::binary);
    uint32_t header[2]{};
    if (!in.read(reinterpret_cast<char*>(header), sizeof(header)) ||
        header[0] > kMaxRecipes || header[1] != kDim) {
        throw std::runtime_error("invalid index header");
    }

    std::vector<Recipe> recipes(header[0]);
    const auto bytes = static_cast<std::streamsize>(recipes.size() * sizeof(Recipe));
    if (bytes != 0 && !in.read(reinterpret_cast<char*>(recipes.data()), bytes)) {
        throw std::runtime_error("truncated or unreadable index");
    }
    if (in.peek() != std::char_traits<char>::eof() || !in.eof() || in.bad()) {
        throw std::runtime_error("invalid index length");
    }

    std::unordered_set<uint32_t> ids;
    ids.reserve(recipes.size());
    for (const Recipe& recipe : recipes) {
        const double norm = squared_norm(recipe.embedding);
        if (!std::isfinite(norm) || std::abs(norm - 1.0) > 1e-3) {
            throw std::runtime_error("index embedding is non-finite or non-unit");
        }
        if (recipe.id == 0 || !ids.insert(recipe.id).second) {
            throw std::runtime_error("index recipe IDs must be positive and unique");
        }
    }
    return recipes;
}

constexpr bool valid_utf8(std::string_view text) {
    for (std::size_t i = 0; i < text.size();) {
        const auto lead = static_cast<unsigned char>(text[i++]);
        if (lead < 0x80) continue;
        if (lead < 0xc2 || lead > 0xf4) return false;

        const std::size_t tails = lead < 0xe0 ? 1 : (lead < 0xf0 ? 2 : 3);
        if (text.size() - i < tails) return false;
        const auto first = static_cast<unsigned char>(text[i]);
        if ((lead == 0xe0 && first < 0xa0) || (lead == 0xed && first >= 0xa0) ||
            (lead == 0xf0 && first < 0x90) || (lead == 0xf4 && first >= 0x90)) {
            return false;
        }
        for (const std::size_t end = i + tails; i < end; ++i) {
            if ((static_cast<unsigned char>(text[i]) & 0xc0) != 0x80) return false;
        }
    }
    return true;
}

static_assert(valid_utf8("\xf0\x9f\x8d\x9c") && !valid_utf8("\xed\xa0\x80") &&
              !valid_utf8("\xf0\x9f\x8d"));

bool read_query(std::string& query) {
    query.clear();
    int byte;
    while ((byte = std::getchar()) != EOF && byte != '\n') {
        if (query.size() == kMaxQueryBytes + 1) {
            throw std::runtime_error("query exceeds 4096 bytes");
        }
        query.push_back(static_cast<char>(byte));
    }
    if (std::ferror(stdin)) throw std::runtime_error("stdin read failed");
    if (byte == EOF && query.empty()) return false;
    if (byte == '\n' && !query.empty() && query.back() == '\r') query.pop_back();
    if (query.size() > kMaxQueryBytes) throw std::runtime_error("query exceeds 4096 bytes");
    if (!valid_utf8(query)) throw std::runtime_error("query is not valid UTF-8");
    return true;
}

bool metadata_equals(const llama_model* model, const char* key, std::string_view expected) {
    char value[32]{};
    return llama_model_meta_val_str(model, key, value, sizeof(value)) ==
               static_cast<int32_t>(expected.size()) &&
           std::string_view(value) == expected;
}

void flush_stdout() {
    if (std::fflush(stdout) != 0 || std::ferror(stdout)) {
        throw std::runtime_error("stdout write failed");
    }
}
}  // namespace

int main(int argc, char** argv) try {
    if (argc != 3) {
        std::fprintf(stderr, "usage: %s MODEL INDEX\n", argv[0]);
        return 2;
    }

    const auto load_start = Clock::now();
    const auto recipes = load_index(argv[2]);
    std::vector<Hit> hits(recipes.size());

    llama_log_set([](ggml_log_level, const char* message, void*) {
        std::fputs(message, stderr);
    }, nullptr);
    const std::string executable = argv[0];
    const auto slash = executable.rfind('/');
    ggml_backend_load_all_from_path(slash == std::string::npos ? "." : executable.substr(0, slash).c_str());
    llama_backend_init();
    struct BackendGuard {
        ~BackendGuard() { llama_backend_free(); }
    } backend_guard;

    ggml_backend_dev_t no_offload[] = {nullptr};
    auto model_params = llama_model_default_params();
    model_params.devices = no_offload;
    model_params.n_gpu_layers = 0;
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
        llama_model_load_from_file(argv[1], model_params), llama_model_free);
    if (!model) throw std::runtime_error("failed to load model");
    if (llama_model_n_embd_out(model.get()) != kDim ||
        !metadata_equals(model.get(), "general.architecture", "qwen3") ||
        !metadata_equals(model.get(), "general.file_type",
                         std::to_string(LLAMA_FTYPE_MOSTLY_Q8_0))) {
        throw std::runtime_error("expected a 1024-dimensional Qwen3 Q8_0 model");
    }

    const auto* vocab = llama_model_get_vocab(model.get());
    if (!vocab || llama_vocab_n_tokens(vocab) <= kEndOfText ||
        std::strcmp(llama_vocab_get_text(vocab, kEndOfText), "<|endoftext|>") != 0) {
        throw std::runtime_error("unexpected Qwen3 pooling token");
    }

    auto params = llama_context_default_params();
    params.n_ctx = params.n_batch = params.n_ubatch = kMaxTokens;
    params.n_seq_max = 1;
    params.n_threads = params.n_threads_batch = 4;
    params.embeddings = true;
    params.attention_type = LLAMA_ATTENTION_TYPE_CAUSAL;
    params.pooling_type = LLAMA_POOLING_TYPE_LAST;
    params.offload_kqv = false;
    params.op_offload = false;
    std::unique_ptr<llama_context, decltype(&llama_free)> ctx(
        llama_init_from_model(model.get(), params), llama_free);
    if (!ctx) throw std::runtime_error("failed to initialize context");

    const auto memory = llama_get_memory(ctx.get());
    if (!memory || llama_n_ctx(ctx.get()) < kMaxTokens ||
        llama_n_batch(ctx.get()) < kMaxTokens || llama_n_ubatch(ctx.get()) < kMaxTokens) {
        throw std::runtime_error("context cannot process a full query in one batch");
    }

    std::array<llama_token, kMaxTokens> tokens{};
    std::array<double, kDim> query_embedding{};
    std::string query;
    query.reserve(kMaxQueryBytes + 1);
    std::printf("READY\t%.3f\n", elapsed_ms(load_start));
    flush_stdout();

    while (read_query(query)) {
        rusage before{}, after{};
        getrusage(RUSAGE_SELF, &before);
        const auto query_start = Clock::now();
        const std::string prompt = kPrefix + query;
        const int32_t n = llama_tokenize(vocab, prompt.data(),
            static_cast<int32_t>(prompt.size()), tokens.data(), kMaxTokens - 1, false, false);
        if (n < 0) throw std::runtime_error("formatted query exceeds 512 tokens including EOS");
        if (n == 0) throw std::runtime_error("tokenizer returned an empty prompt");
        tokens[n] = kEndOfText;

        // In llama.cpp, null positions and sequence IDs use sequence 0.
        // Null logits enables every token in embedding mode, as pooling requires.
        llama_batch batch{};
        batch.n_tokens = n + 1;
        batch.token = tokens.data();
        llama_memory_clear(memory, false);
        const int status = llama_decode(ctx.get(), batch);
        if (status != 0) {
            throw std::runtime_error("llama_decode failed with status " + std::to_string(status));
        }

        // The sequence getter synchronizes decode before returning the pooled output.
        const float* embedding = llama_get_embeddings_seq(ctx.get(), 0);
        if (!embedding) throw std::runtime_error("missing pooled query embedding");
        const double norm = squared_norm(embedding);
        if (!std::isfinite(norm) || norm <= 0.0) {
            throw std::runtime_error("query embedding is non-finite or zero");
        }
        const double inv_norm = 1.0 / std::sqrt(norm);
        for (int32_t j = 0; j < kDim; ++j) {
            query_embedding[j] = embedding[j] * inv_norm;
        }

        for (std::size_t i = 0; i < recipes.size(); ++i) {
            double score = 0;
            for (int32_t j = 0; j < kDim; ++j) {
                score += query_embedding[j] * recipes[i].embedding[j];
            }
            hits[i] = {score, recipes[i].id};
        }
        std::sort(hits.begin(), hits.end(), [](const Hit& a, const Hit& b) {
            if (a.score != b.score) return a.score > b.score;
            return a.id < b.id;
        });

        getrusage(RUSAGE_SELF, &after);
        auto cpu_us = [](const rusage& r) {
            return 1000000LL * (r.ru_utime.tv_sec + r.ru_stime.tv_sec)
                + r.ru_utime.tv_usec + r.ru_stime.tv_usec;
        };
        std::fprintf(stderr, "CW_RESOURCE %ld %lld\n", after.ru_maxrss, cpu_us(after) - cpu_us(before));
        std::printf("R\t%.3f\t", elapsed_ms(query_start));
        for (std::size_t i = 0; i < hits.size(); ++i) {
            if (i != 0) std::putchar(',');
            std::printf("%" PRIu32, hits[i].id);
        }
        std::putchar('\n');
        flush_stdout();
    }
    return 0;
} catch (const std::exception& error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
