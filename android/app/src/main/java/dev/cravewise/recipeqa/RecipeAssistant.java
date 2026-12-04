package dev.cravewise.recipeqa;

import android.app.Activity;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;
import io.flutter.plugin.common.BinaryMessenger;
import io.flutter.plugin.common.MethodCall;
import io.flutter.plugin.common.MethodChannel;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** All channel and conversation state is owned by the main thread. */
public final class RecipeAssistant {
    private static final String CHANNEL = "com.cravewise.cravewise/recipeAssistant";
    private static final Pattern SOURCE_ID = Pattern.compile("[BPDRI]|G[1-9]|S[1-9]\\d{0,2}|I[1-9]\\d?");
    private static final String TIMING = "CraveWiseLocalTiming";
    private final boolean debugBuild;
    private final Activity activity;
    private static final int PICK_MODEL = 0x4357;
    private MethodChannel.Result picker;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final MethodChannel channel;
    private final ModelDownload download;
    private final LocalModel model;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final ScheduledThreadPoolExecutor timer = new ScheduledThreadPoolExecutor(1);
    private final Set<String> usedSessions = new HashSet<>();
    private String session;
    private RecipeChat chat;
    private Turn turn;
    private boolean foreground, disposed;

    private static final class Turn {
        final MethodChannel.Result reply;
        Future<?> task;
        String stage = "Preparing your question…";

        Turn(MethodChannel.Result reply) { this.reply = reply; }
    }

    public RecipeAssistant(Activity context, BinaryMessenger messenger) {
        activity = context;
        debugBuild = (context.getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0;
        download = ModelDownload.get(context);
        model = new LocalModel(context, download.files);
        timer.setRemoveOnCancelPolicy(true);
        channel = new MethodChannel(messenger, CHANNEL);
        channel.setMethodCallHandler(this::handle);
    }

    public void resume() { foreground = true; }

    public void onActivityResult(int request, int code, Intent data) {
        if (request != PICK_MODEL || picker == null) return;
        MethodChannel.Result reply = picker;
        picker = null;
        if (code != Activity.RESULT_OK) reply.success(null);
        else if (debugBuild && model.supported() && data != null && download.importReview(data.getData())) reply.success(null);
        else reply.error("unavailable", "The review model cannot be imported now.", null);
    }

    public void pause() {
        foreground = false;
        release("The answer paused when you left the app. You can ask again.");
    }

    public void trimMemory() {
        release("The phone released the local model to free memory. You can ask again.");
    }

    public void dispose() {
        disposed = true;
        if (picker != null) { picker.success(null); picker = null; }
        channel.setMethodCallHandler(null);
        close();
        usedSessions.clear();
        worker.shutdownNow();
        timer.shutdownNow();
    }

    private void handle(MethodCall call, MethodChannel.Result result) {
        switch (call.method) {
            case "importReview":
                if (!debugBuild || !foreground || !model.supported() || picker != null || !download.canImport()) {
                    result.error("unavailable", "The review model cannot be imported now.", null);
                    return;
                }
                picker = result;
                try {
                    Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("*/*").putExtra(Intent.EXTRA_LOCAL_ONLY, true);
                    activity.startActivityForResult(intent, PICK_MODEL);
                } catch (RuntimeException unavailable) {
                    picker = null;
                    result.error("picker", "Android could not open the file picker.", null);
                }
                return;
            case "status":
                Map<String, Object> state = download.status(model.supported());
                if (turn != null) {
                    state.put("stage", "answering");
                    state.put("message", turn.stage);
                }
                result.success(state);
                return;
            case "download":
                if (!model.supported()) result.error("unsupported", "This device does not support the local model.", null);
                else if (!download.start()) result.error("busy", "Wait for the local model to finish being removed.", null);
                else result.success(null);
                return;
            case "cancelDownload":
                download.cancel();
                result.success(null);
                return;
            case "remove":
                release("The local model is being removed. You can read the recipe.");
                if (!download.remove(ok -> main.post(() -> {
                    if (disposed) return;
                    if (ok) result.success(null);
                    else result.error("storage", "The phone could not remove the local model. Try again.", null);
                }))) result.error("busy", "The local model is already being removed.", null);
                return;
            case "open": case "ask": case "cancel": case "close":
                break;
            default:
                result.notImplemented();
                return;
        }
        try {
            Map<?, ?> args = map(call.arguments);
            String token = text(args.get("session"), 128);
            if (token.trim().isEmpty()) throw new JSONException("Missing session");
            switch (call.method) {
                case "open": open(token, args, result); break;
                case "ask": ask(token, text(args.get("question"), 300).trim(), result); break;
                case "cancel":
                    if (token.equals(session)) release("Answer cancelled. You can ask again.");
                    result.success(null);
                    break;
                case "close":
                    usedSessions.add(token);
                    if (token.equals(session)) close();
                    result.success(null);
                    break;
            }
        } catch (JSONException ignored) {
            result.error("input", "The local assistant could not read this recipe or question.", null);
        }
    }

    private void open(String token, Map<?, ?> args, MethodChannel.Result result) throws JSONException {
        if (token.equals(session)) {
            result.success(null);
            return;
        }
        if (!usedSessions.add(token)) {
            expired(result);
            return;
        }
        close();
        Map<?, ?> meal = map(args.get("meal")), response = map(args.get("response"));
        Map<?, ?> facts = map(meal.get("evidence"));
        if (facts.size() > 320) throw new JSONException("Too many sources");
        JSONObject evidence = new JSONObject();
        int size = 0;
        for (Map.Entry<?, ?> entry : facts.entrySet()) {
            String id = text(entry.getKey(), 4);
            if (!SOURCE_ID.matcher(id).matches()) throw new JSONException("Invalid source ID");
            String source = text(entry.getValue(), 12_000);
            size += source.length();
            if (size > 65_536) throw new JSONException("Too much evidence");
            evidence.put(id, source);
        }
        Map<?, ?> request = map(response.get("request"));
        Object budget = request.get("budget");
        if (budget != null && !(budget instanceof Number)) throw new JSONException("Invalid budget");
        JSONObject applied = new JSONObject().put("craving", text(request.get("craving"), 4_096))
                .put("available_ingredients", strings(request.get("available_ingredients")))
                .put("restrictions", strings(request.get("restrictions")))
                .put("budget", budget == null ? JSONObject.NULL : budget);
        chat = new RecipeChat(new JSONObject().put("name", text(meal.get("name"), 1_024)).put("evidence", evidence),
                new JSONObject().put("request", applied).put("status", text(response.get("status"), 64))
                        .put("as_of", text(response.get("as_of"), 128)));
        session = token;
        result.success(null);
    }

    private void ask(String token, String question, MethodChannel.Result result) {
        if (!token.equals(session)) {
            expired(result);
        } else if (!foreground) {
            result.error("paused", "Return to the app to ask a question.", null);
        } else if (question.isEmpty()) {
            result.error("input", "Enter a question of 1 to 300 characters.", null);
        } else if (turn != null) {
            result.error("busy", "Wait for the current answer or cancel it first.", null);
        } else {
            RecipeChat selected = chat;
            Turn next = new Turn(result);
            turn = next;
            next.task = worker.submit(() -> answer(selected, next, question));
        }
    }

    private void answer(RecipeChat selected, Turn next, String question) {
        try {
            JSONObject answer = selected.answer(question, (recipe, history, input) -> {
                if (download.mayGenerate()) {
                    try {
                        return model.generate(recipe, history, input, timer, stage -> main.post(() -> {
                            if (turn == next) next.stage = stage;
                        }));
                    } catch (Exception ignored) {
                        // Let the original passage renderer supply the source excerpt.
                        if (Thread.currentThread().isInterrupted()) throw new CancellationException();
                    }
                }
                return new JSONObject().put("raw", "UNKNOWN");
            });
            String shown = answer.getString("displayed");
            LinkedHashSet<String> ids = new LinkedHashSet<>();
            String guide = answer.optString("reference_id");
            if (guide.matches("G[1-9]") && selected.evidence.has(guide)) ids.add(guide);
            Matcher references = RecipeChat.CITATION.matcher(shown);
            while (references.find()) if (selected.evidence.has(references.group(1))) ids.add(references.group(1));
            main.post(() -> {
                if (turn != next || chat != selected) return;
                turn = null;
                try {
                    selected.complete(question, shown);
                    Map<String, Object> reply = new HashMap<>();
                    reply.put("text", shown.isEmpty() ? RecipeAnswer.UNKNOWN : shown);
                    reply.put("citations", new ArrayList<>(ids));
                    Object advice = answer.opt("advice");
                    if (advice instanceof String) reply.put("advice", advice);
                    Object answerKind = answer.opt("answer_kind");
                    if (answerKind instanceof String) reply.put("answer_kind", answerKind);
                    if (debugBuild && android.util.Log.isLoggable(TIMING, android.util.Log.DEBUG)) {
                        // Developer opt-in. Keep all recipe, account, question and answer text out of logs.
                        android.util.Log.d(TIMING, "shown_ms=" + answer.optLong("shown_ms")
                                + " output_tokens=" + answer.optInt("output_tokens")
                                + " first_ms=" + answer.optLong("first_token_wall_ms")
                                + " peak_kib=" + answer.optLong("peak_rss_kib")
                                + " cached_tokens=" + answer.optInt("cached_tokens"));
                    }
                    next.reply.success(reply);
                } catch (JSONException ignored) {
                    answerError(next);
                }
            });
        } catch (Exception ignored) {
            main.post(() -> {
                if (turn != next || chat != selected) return;
                turn = null;
                answerError(next);
            });
        }
    }

    private static void answerError(Turn next) {
        next.reply.error("answer", "The assistant could not answer. Check the original recipe or try again.", null);
    }

    private static void expired(MethodChannel.Result result) {
        result.error("session", "This conversation has ended. Open the current recipe to ask again.", null);
    }

    private void close() {
        chat = null;
        session = null;
        release("This conversation has ended.");
    }

    private void release(String reason) {
        Turn old = turn;
        turn = null;
        if (old != null) old.task.cancel(true);
        model.cancel();
        if (old != null && !disposed) old.reply.error("cancelled", reason, null);
    }

    private static Map<?, ?> map(Object value) throws JSONException {
        if (!(value instanceof Map)) throw new JSONException("Expected a map");
        return (Map<?, ?>) value;
    }

    private static String text(Object value, int limit) throws JSONException {
        if (!(value instanceof String) || ((String) value).length() > limit) throw new JSONException("Invalid text");
        return (String) value;
    }

    private static JSONArray strings(Object value) throws JSONException {
        if (!(value instanceof List) || ((List<?>) value).size() > 256) throw new JSONException("Invalid list");
        JSONArray result = new JSONArray();
        for (Object item : (List<?>) value) result.put(text(item, 400));
        return result;
    }
}
