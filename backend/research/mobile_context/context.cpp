#include "llama.h"
#include "ggml-backend.h"

#include <sys/resource.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cinttypes>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <numeric>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;

constexpr uint32_t kRankTokens = 1536;
constexpr uint32_t kVerifyTokens = 2048;
constexpr std::size_t kMaxLineBytes = 256 * 1024;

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

bool read_line(std::string& line) {
    line.clear();
    int byte;
    while ((byte = std::getchar()) != EOF && byte != '\n') {
        if (line.size() == kMaxLineBytes + 1) {
            throw std::runtime_error("TSV line exceeds 256 KiB");
        }
        line.push_back(static_cast<char>(byte));
    }
    if (std::ferror(stdin)) throw std::runtime_error("stdin read failed");
    if (byte == EOF && line.empty()) return false;
    if (byte == '\n' && !line.empty() && line.back() == '\r') line.pop_back();
    if (line.size() > kMaxLineBytes) throw std::runtime_error("TSV line exceeds 256 KiB");
    return true;
}

std::array<std::string_view, 4> split_row(std::string_view line) {
    std::array<std::string_view, 4> fields;
    for (std::size_t i = 0; i < fields.size() - 1; ++i) {
        const auto tab = line.find('\t');
        if (tab == std::string_view::npos) throw std::runtime_error("expected four TSV fields");
        fields[i] = line.substr(0, tab);
        line.remove_prefix(tab + 1);
    }
    if (line.find('\t') != std::string_view::npos) throw std::runtime_error("expected four TSV fields");
    fields.back() = line;

    const auto id = fields.front();
    if (id.empty() ||
        id.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:_-") !=
            std::string_view::npos) {
        throw std::runtime_error("invalid row ID");
    }
    return fields;
}

int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

std::string unhex(std::string_view hex, const char* field) {
    if (hex.size() % 2 != 0) throw std::runtime_error(std::string(field) + " has odd-length hex");
    std::string text(hex.size() / 2, '\0');
    for (std::size_t i = 0; i < text.size(); ++i) {
        const int high = hex_digit(hex[2 * i]);
        const int low = hex_digit(hex[2 * i + 1]);
        if (high < 0 || low < 0) throw std::runtime_error(std::string(field) + " has invalid hex");
        text[i] = static_cast<char>(16 * high + low);
    }
    if (!valid_utf8(text)) throw std::runtime_error(std::string(field) + " is not valid UTF-8");
    return text;
}

std::vector<llama_token> tokenize(const llama_vocab* vocab, std::string_view text, bool parse_special) {
    if (text.empty()) return {};

    std::vector<llama_token> tokens(text.size());
    const auto encode = [&] {
        return llama_tokenize(vocab, text.data(), static_cast<int32_t>(text.size()),
            tokens.data(), static_cast<int32_t>(tokens.size()), false, parse_special);
    };
    int32_t count = encode();
    if (count < 0) {
        if (count < -static_cast<int32_t>(kMaxLineBytes)) {
            throw std::runtime_error("tokenizer exceeded the input bound");
        }
        tokens.resize(static_cast<std::size_t>(-count));
        count = encode();
    }
    if (count < 0 || static_cast<std::size_t>(count) > tokens.size()) {
        throw std::runtime_error("tokenization failed");
    }
    tokens.resize(static_cast<std::size_t>(count));
    return tokens;
}

constexpr double expected_grade(const std::array<double, 4>& probs) {
    return std::clamp(probs[0] + (2.0 / 3.0) * probs[1] + (1.0 / 3.0) * probs[2], 0.0, 1.0);
}

static_assert(expected_grade({1.0, 0.0, 0.0, 0.0}) == 1.0 &&
              expected_grade({0.0, 1.0, 0.0, 0.0}) == 2.0 / 3.0 &&
              expected_grade({0.0, 0.0, 1.0, 0.0}) == 1.0 / 3.0 &&
              expected_grade({0.0, 0.0, 0.0, 1.0}) == 0.0);

double elapsed_ms(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

rusage process_usage() {
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) != 0) throw std::runtime_error("getrusage failed");
    return usage;
}

double cpu_ms(const rusage& usage) {
    return 1000.0 * (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) +
        0.001 * (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec);
}

void flush_stdout() {
    if (std::fflush(stdout) != 0 || std::ferror(stdout)) {
        throw std::runtime_error("stdout write failed");
    }
}
}  // namespace

int main(int argc, char** argv) try {
    if (argc < 3 || argc > 4 ||
        (std::string_view(argv[2]) != "rank" && std::string_view(argv[2]) != "verify")) {
        std::fprintf(stderr, "usage: %s MODEL {rank|verify} [THREADS]\n", argv[0]);
        return 2;
    }
    const bool rank = std::string_view(argv[2]) == "rank";
    const uint32_t max_tokens = rank ? kRankTokens : kVerifyTokens;

    int threads = 4;
    if (argc == 4) {
        const std::string_view argument = argv[3];
        const auto end = argument.data() + argument.size();
        const auto parsed = std::from_chars(argument.data(), end, threads);
        if (parsed.ec != std::errc{} || parsed.ptr != end || threads < 1 || threads > 64) {
            std::fprintf(stderr, "THREADS must be an integer from 1 to 64\n");
            return 2;
        }
    }

    const auto load_start = Clock::now();
    const bool trace = std::getenv("CW_CONTEXT_TRACE") != nullptr;
    llama_log_set([](ggml_log_level, const char* message, void*) {
        std::fputs(message, stderr);
    }, nullptr);
    const std::string executable = argv[0];
    const auto slash = executable.rfind('/');
    const auto backend_dir = slash == std::string::npos ? "." : executable.substr(0, slash + 1);
    ggml_backend_load_all_from_path(backend_dir.c_str());
    llama_backend_init();
    struct BackendGuard {
        ~BackendGuard() { llama_backend_free(); }
    } backend_guard;

    const bool vulkan = std::getenv("CW_CONTEXT_VULKAN") != nullptr;
    ggml_backend_dev_t devices[] = {nullptr, nullptr};
    if (vulkan) {
        for (size_t i = 0; i < ggml_backend_dev_count(); ++i) {
            auto dev = ggml_backend_dev_get(i);
            const auto reg = ggml_backend_dev_backend_reg(dev);
            if (std::string_view(ggml_backend_reg_name(reg)) == "Vulkan") {
                devices[0] = dev;
                break;
            }
        }
        if (!devices[0]) throw std::runtime_error("requested Vulkan backend is unavailable");
        std::fprintf(stderr, "CW_VULKAN_DEVICE %s\n", ggml_backend_dev_description(devices[0]));
    }
    auto model_params = llama_model_default_params();
    model_params.devices = devices;
    model_params.n_gpu_layers = vulkan ? 99 : 0;
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
        llama_model_load_from_file(argv[1], model_params), llama_model_free);
    if (!model) throw std::runtime_error("failed to load model");

    char architecture[32]{};
    if (llama_model_meta_val_str(model.get(), "general.architecture", architecture,
                                sizeof(architecture)) != 5 ||
        std::string_view(architecture) != "qwen3" ||
        llama_model_has_encoder(model.get()) || !llama_model_has_decoder(model.get()) ||
        llama_model_n_swa(model.get()) != 0) {
        throw std::runtime_error("expected a full-attention Qwen3 causal LM GGUF");
    }
    const auto* vocab = llama_model_get_vocab(model.get());
    const int32_t n_vocab = vocab ? llama_vocab_n_tokens(vocab) : 0;
    if (n_vocab <= 0) throw std::runtime_error("model has no vocabulary");

    const char* const rank_labels[] = {"no", "yes"};
    const char* const verify_labels[] = {"A", "B", "C", "D"};
    const auto* labels = rank ? rank_labels : verify_labels;
    const int n_labels = rank ? 2 : 4;
    std::array<llama_token, 4> label_ids{};
    for (int i = 0; i < n_labels; ++i) {
        const std::string_view label = labels[i];
        const auto tokens = tokenize(vocab, label, false);
        if (tokens.size() != 1 || tokens.front() < 0 || tokens.front() >= n_vocab) {
            throw std::runtime_error("expected a single vocabulary token for label " + std::string(label));
        }
        const auto id = tokens.front();
        char piece[8];
        const auto size = llama_token_to_piece(vocab, id, piece, sizeof(piece), 0, false);
        if (size != static_cast<int32_t>(label.size()) ||
            std::string_view(piece, label.size()) != label ||
            llama_vocab_is_control(vocab, id) || llama_vocab_is_eog(vocab, id) ||
            std::find(label_ids.begin(), label_ids.begin() + i, id) != label_ids.begin() + i) {
            throw std::runtime_error("invalid token ID for label " + std::string(label));
        }
        label_ids[i] = id;
    }

    auto params = llama_context_default_params();
    params.n_ctx = params.n_batch = max_tokens;
    params.n_ubatch = 512;
    params.n_seq_max = 1;
    params.n_threads = params.n_threads_batch = threads;
    params.embeddings = false;
    params.attention_type = LLAMA_ATTENTION_TYPE_CAUSAL;
    params.pooling_type = LLAMA_POOLING_TYPE_NONE;
    params.offload_kqv = false;
    params.op_offload = false;
    std::unique_ptr<llama_context, decltype(&llama_free)> ctx(
        llama_init_from_model(model.get(), params), llama_free);
    if (!ctx) throw std::runtime_error("failed to initialize context");

    const auto memory = llama_get_memory(ctx.get());
    if (!memory || llama_n_ctx_seq(ctx.get()) < max_tokens || llama_n_batch(ctx.get()) < max_tokens) {
        throw std::runtime_error("context cannot process the stage token budget");
    }

    std::array<llama_pos, kVerifyTokens> positions{};
    std::iota(positions.begin(), positions.end(), 0);
    std::vector<llama_token> previous;
    std::string line;

    std::printf("{\"ready\":true,\"stage\":\"%s\",\"load_ms\":%.3f,\"threads\":%d,"
                "\"max_tokens\":%" PRIu32 ",\"model\":{\"architecture\":\"qwen3\","
                "\"parameters\":%" PRIu64 ",\"bytes\":%" PRIu64 ",\"vocab_size\":%" PRId32
                "},\"label_ids\":{",
                argv[2], elapsed_ms(load_start), threads, max_tokens,
                llama_model_n_params(model.get()), llama_model_size(model.get()), n_vocab);
    for (int i = 0; i < n_labels; ++i) {
        std::printf("%s\"%s\":%" PRId32, i == 0 ? "" : ",", labels[i], label_ids[i]);
    }
    std::puts("}}");
    flush_stdout();

    for (std::size_t row = 1;; ++row) {
        try {
            if (!read_line(line)) break;
            const auto start = Clock::now();
            const auto before = process_usage();
            const auto fields = split_row(line);

            auto tokens = tokenize(vocab, unhex(fields[1], "PREFIX"), true);
            const auto suffix = tokenize(vocab, unhex(fields[3], "SUFFIX"), true);
            if (tokens.size() + suffix.size() > max_tokens) {
                throw std::runtime_error("trusted prompt exceeds the stage token budget");
            }
            const auto body = tokenize(vocab, unhex(fields[2], "BODY"), false);
            const auto kept = std::min(body.size(), max_tokens - tokens.size() - suffix.size());
            tokens.insert(tokens.end(), body.begin(), body.begin() + kept);
            tokens.insert(tokens.end(), suffix.begin(), suffix.end());
            if (tokens.empty()) throw std::runtime_error("empty tokenized prompt");

            // Decode the final token again even when the entire new prompt is cached.
            const auto common = std::mismatch(tokens.begin(), tokens.end() - 1,
                previous.begin(), previous.end()).first;
            const auto cached = static_cast<llama_pos>(common - tokens.begin());
            if (cached < static_cast<llama_pos>(previous.size()) &&
                !llama_memory_seq_rm(memory, 0, cached, -1)) {
                throw std::runtime_error("failed to trim the KV cache");
            }
            if (llama_memory_seq_pos_max(memory, 0) != cached - 1) {
                throw std::runtime_error("unexpected KV cache position");
            }

            const auto count = static_cast<int32_t>(tokens.size());
            llama_batch batch{};
            batch.n_tokens = count - cached;
            batch.token = tokens.data() + cached;
            batch.pos = positions.data() + cached;
            // Null sequence and logits arrays select sequence 0 and final-token output.
            const int status = llama_decode(ctx.get(), batch);
            if (status != 0) {
                throw std::runtime_error("llama_decode failed with status " + std::to_string(status));
            }
            const float* logits = llama_get_logits_ith(ctx.get(), -1);
            if (!logits || !std::all_of(logits, logits + n_vocab,
                                       [](float value) { return std::isfinite(value); })) {
                throw std::runtime_error("missing or non-finite final-token logits");
            }

            std::array<double, 4> probs{};
            for (int i = 0; i < n_labels; ++i) probs[i] = logits[label_ids[i]];
            const double peak = *std::max_element(probs.begin(), probs.begin() + n_labels);
            double total = 0.0;
            for (int i = 0; i < n_labels; ++i) {
                probs[i] = std::exp(probs[i] - peak);
                total += probs[i];
            }
            if (!std::isfinite(total) || total <= 0.0) {
                throw std::runtime_error("invalid label softmax");
            }
            for (int i = 0; i < n_labels; ++i) probs[i] /= total;
            const double score = rank ? probs[1] : expected_grade(probs);
            previous.swap(tokens);

            const auto after = process_usage();
            const auto id = fields[0];
            if (trace) {
                std::fprintf(stderr, "CW_TRACE {\"id\":\"%.*s\",\"body_before\":%zu,\"body_kept\":%zu,\"ids\":[",
                             static_cast<int>(id.size()), id.data(), body.size(), kept);
                for (std::size_t i = 0; i < previous.size(); ++i) {
                    std::fprintf(stderr, "%s%d", i ? "," : "", previous[i]);
                }
                std::fputs("],\"label_logits\":[", stderr);
                for (int i = 0; i < n_labels; ++i) {
                    std::fprintf(stderr, "%s%.9g", i ? "," : "", logits[label_ids[i]]);
                }
                std::fputs("]}\n", stderr);
            }
            std::printf("{\"id\":\"%.*s\",\"probs\":[", static_cast<int>(id.size()), id.data());
            for (int i = 0; i < n_labels; ++i) {
                std::printf("%s%.9g", i == 0 ? "" : ",", probs[i]);
            }
            std::printf("],\"score\":%.9g,\"tokens\":%" PRId32 ",\"body_truncated\":%s,"
                        "\"cached_tokens\":%" PRId32 ",\"ms\":%.3f,\"cpu_ms\":%.3f,"
                        "\"rss_kib\":%ld}\n",
                        score, count, kept < body.size() ? "true" : "false",
                        cached, elapsed_ms(start), cpu_ms(after) - cpu_ms(before), after.ru_maxrss);
            flush_stdout();
        } catch (const std::exception& error) {
            throw std::runtime_error("row " + std::to_string(row) + ": " + error.what());
        }
    }
    return 0;
} catch (const std::exception& error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
