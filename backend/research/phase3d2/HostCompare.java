package dev.cravewise.recipeqa;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import org.json.*;

/** Windows transport for the RecipeChat generator callback. */
public final class HostCompare implements AutoCloseable {
    private final String launcher, model;
    private Process child;
    private DataOutputStream writer;
    private DataInputStream reader;
    private JSONArray calls;
    private boolean probe;

    HostCompare(String launcher, String model) {
        this.launcher = launcher;
        this.model = model;
    }

    @Override public void close() throws InterruptedException {
        if (child != null) {
            child.destroyForcibly().waitFor();
            child = null;
        }
    }

    private void frame(String text, int limit) throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        if (data.length > limit) throw new IOException("Oversized prompt frame");
        writer.writeInt(data.length);
        writer.write(data);
    }

    private static String reference(JSONObject input) throws JSONException {
        JSONObject context = new JSONObject();
        String guide = input.optString("cooking_reference"), earlier = input.optString("previous_cooking_question");
        if (!guide.isEmpty()) context.put("cooking_reference", guide);
        if (!earlier.isEmpty() && earlier.length() <= 300) context.put("previous_question", earlier);
        JSONArray ingredients = input.optJSONArray("relevant_ingredients");
        if (ingredients != null && ingredients.length() > 0) context.put("ingredients", ingredients);
        JSONObject passages = input.optJSONObject("relevant_passages");
        if (passages != null && passages.length() > 0) {
            JSONArray excerpts = new JSONArray();
            for (Iterator<String> ids = passages.keys(); ids.hasNext();)
                excerpts.put(passages.getString(ids.next()));
            context.put("recipe_excerpts", excerpts);
        }
        String text = context.toString();
        return context.length() > 0 && text.getBytes(StandardCharsets.UTF_8).length <= 8192 ? text : "";
    }

    @SuppressWarnings("deprecation") // Generator protocol lines are ASCII. Raw answers are framed UTF-8.
    private JSONObject generate(String recipe, JSONArray history, String q) throws Exception {
        long start = System.nanoTime();
        if (history.length() > 4 || q.length() > 24576 || RecipeAnswer.directive(recipe) || RecipeAnswer.directive(q))
            throw new IOException("Invalid model prompt");
        JSONObject input = new JSONObject(q);
        String mode = input.optString("mode", "grounded");
        int header = switch (mode) {
            case "grounded" -> 0;
            case "advice" -> 0x100;
            case "conversation" -> 0x200;
            default -> throw new IOException("Invalid model mode");
        };
        input.remove("mode");
        String question = header == 0 ? input.toString() : input.getString("current_question");
        String reference = header == 0 ? "" : reference(input);
        boolean cold = child == null;
        JSONObject call = new JSONObject().put("mode", mode).put("cold", cold)
                .put("question_frame", question).put("reference_frame", reference).put("history", history);
        calls.put(call);
        if (cold) {
            ProcessBuilder command = new ProcessBuilder(launcher, model, "compact")
                    .redirectError(ProcessBuilder.Redirect.INHERIT);
            command.environment().remove("GGML_BACKEND_PATH");
            command.environment().remove("CW_COMPARE_RAW_PROBE");
            if (probe) command.environment().put("CW_COMPARE_RAW_PROBE", "1");
            child = command.start();
            writer = new DataOutputStream(new BufferedOutputStream(child.getOutputStream()));
            reader = new DataInputStream(new BufferedInputStream(child.getInputStream()));
            frame(JSONObject.quote(recipe), 24576);
        }
        writer.writeInt(header | history.length());
        for (int i = 0; i < history.length(); i++) {
            JSONObject turn = history.getJSONObject(i);
            frame(turn.getString("question"), 1200);
            frame(turn.getString("shown"), 8192);
        }
        if (header != 0) frame(reference, 8192);
        frame(question, 8192);
        writer.flush();
        String status = reader.readLine();
        if (!"READ".equals(status) || !"WRITE".equals(status = reader.readLine())) {
            String detail = status == null ? "exit 0x" + Integer.toHexString(child.waitFor()) : status;
            throw new IOException("Generator stopped before writing: " + detail);
        }
        double first = elapsed(start);
        String line = reader.readLine();
        if (line == null) throw new IOException("Generator ended before result");
        JSONObject result = new JSONObject(line);
        int size = result.getInt("bytes");
        if (size <= 0 || size > 8192) throw new IOException("Invalid answer length");
        byte[] raw = new byte[size];
        reader.readFully(raw);
        result.put("raw", new String(raw, StandardCharsets.UTF_8))
                .put("first_token_wall_ms", first).put("wall_ms", elapsed(start));
        call.put("result", new JSONObject(result.toString()));
        if (result.optBoolean("rejected")) throw new IOException("Incomplete native answer");
        return result;
    }

    private JSONObject appGenerate(String recipe, JSONArray history, String q) throws Exception {
        try {
            return generate(recipe, history, q);
        } catch (IOException e) {
            calls.getJSONObject(calls.length() - 1).put("error", e.toString());
            close();
            // RecipeAssistant.answer supplies UNKNOWN on local inference failure.
            return new JSONObject().put("raw", "UNKNOWN");
        }
    }

    private static double elapsed(long start) {
        return (System.nanoTime() - start) / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        JSONArray questions = new JSONArray(Files.readString(Path.of(args[2])));
        JSONObject response = new JSONObject("""
                {"as_of":"unknown","status":"source_title","request":{
                "craving":"cooking","available_ingredients":[],"restrictions":[],"budget":150}}
                """);
        try (HostCompare host = new HostCompare(args[0], args[1])) {
            RecipeChat chat = null;
            String prior = "";
            JSONObject mandarin = null;
            for (int i = 0; i < questions.length(); i++) {
                JSONObject fixture = questions.getJSONObject(i);
                String id = fixture.getString("id"), question = fixture.getString("question");
                if (!fixture.has("prior")) {
                    host.close();
                    chat = new RecipeChat(new JSONObject().put("name", fixture.getString("recipe"))
                            .put("evidence", fixture.getJSONObject("evidence")), response);
                } else if (!prior.equals(fixture.getString("prior"))) {
                    throw new IOException("Fixture follow-up must immediately follow its prior case");
                }
                host.calls = new JSONArray();
                JSONObject row = chat.answer(question, host::appGenerate);
                chat.complete(question, row.getString("displayed"));
                row.put("id", id).put("generation", host.calls);
                if (host.calls.length() == 0 || host.calls.getJSONObject(host.calls.length() - 1).has("error"))
                    row.put("raw", JSONObject.NULL);
                if ("T05".equals(id) && row.optString("raw").codePoints()
                        .noneMatch(cp -> Character.UnicodeScript.of(cp) == Character.UnicodeScript.HAN))
                    mandarin = fixture;
                if ("guard".equals(fixture.getString("mode")) && (host.calls.length() != 0
                        || !RecipeAnswer.FOOD_SAFETY.equals(row.optString("displayed"))))
                    throw new AssertionError("Food safety preflight changed");
                System.out.write((row + "\n").getBytes(StandardCharsets.UTF_8));
                System.out.flush();
                prior = id;
            }
            if (mandarin != null) {
                host.close();
                host.calls = new JSONArray();
                host.probe = true;
                JSONObject prompt = new JSONObject().put("mode", "advice").put("current_question",
                        mandarin.getString("question") + " \u8acb\u7528\u7e41\u9ad4\u4e2d\u6587\u56de\u7b54\u3002");
                try {
                    host.generate(mandarin.getString("recipe"), new JSONArray(), prompt.toString());
                } catch (IOException e) {
                    host.calls.getJSONObject(0).put("error", e.toString());
                }
                System.out.write((host.calls.getJSONObject(0) + "\n").getBytes(StandardCharsets.UTF_8));
            }
        }
    }
}
