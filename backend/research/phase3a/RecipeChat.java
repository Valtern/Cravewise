package dev.cravewise.recipeqa;

import android.os.SystemClock;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledExecutorService;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.*;

/** One selected recipe and applied search. Only completed, displayed answers enter history. */
final class RecipeChat {
    static final Pattern CITATION = Pattern.compile("\\[(S[1-9]\\d*|I\\d*|[BPDR])\\]");
    private static final Pattern REFERENCE = Pattern.compile("(?i)\\b(it|that|them|those|this|then|next|afterwards)\\b");
    private static final String NEED_STEP = "Which step or ingredient do you mean in this recipe?";
    final JSONObject meal, prefix, evidence;
    private final JSONArray recent = new JSONArray();

    RecipeChat(JSONObject meal, JSONObject response) throws JSONException {
        this.meal = meal;
        prefix = RecipeAnswer.prompt("", meal, response);
        prefix.remove("question");
        evidence = new JSONObject(meal.getJSONObject("evidence").toString());
        prefix.put("evidence", new JSONObject(evidence.toString()));
        String status = response.getString("status");
        String ranking = status.equals("semantic") ? "The catalog ordered eligible recipes by relevance to the craving."
                : status.equals("source_title") ? "The search matched a catalog title."
                : "The catalog did not confirm a specific craving match.";
        evidence.put("R", "This recipe passed the applied search constraints. " + ranking);
    }

    synchronized void complete(String q, String shown) throws JSONException {
        if (RecipeAnswer.preflight(q, meal) != null || RecipeAnswer.UNSUPPORTED.equals(shown)
                || shown.startsWith("I couldn’t verify the wording.") || NEED_STEP.equals(shown)) return;
        if (recent.length() == 4) recent.remove(0);
        recent.put(new JSONObject().put("question", q).put("shown", shown));
    }

    private synchronized JSONArray history() throws JSONException {
        JSONArray result = new JSONArray();
        int first = recent.length();
        while (first > 0 && recent.getJSONObject(first - 1).getString("shown")
                .getBytes(StandardCharsets.UTF_8).length <= 8192) first--;
        for (int i = first; i < recent.length(); i++) result.put(recent.getJSONObject(i));
        return result;
    }

    JSONObject answer(String question, LocalModel model, ScheduledExecutorService timer,
                      LocalModel.Progress progress) throws Exception {
        long start = SystemClock.elapsedRealtime();
        JSONObject run = new JSONObject();
        String shown = RecipeAnswer.preflight(question, meal);
        if (shown == null) shown = RecipeAnswer.namedIngredientAmount(question, evidence);
        if (shown == null) {
            JSONArray turns = history();
            if (turns.length() == 0 && question.matches("(?i)^(?:what (?:do I use for|happens after|comes after) (?:that|it)|what about (?:that|it))[?.! ]*$"))
                return run.put("displayed", NEED_STEP).put("shown_ms", SystemClock.elapsedRealtime() - start);
            JSONObject focus = new JSONObject();
            if (turns.length() > 0 && REFERENCE.matcher(question).find()) {
                Matcher refs = CITATION.matcher(turns.getJSONObject(turns.length() - 1).getString("shown"));
                while (refs.find() && focus.length() < 3) {
                    String id = refs.group(1);
                    String passage = evidence.optString(id);
                    if (!passage.isEmpty() && passage.length() <= 420) focus.put(id, passage);
                }
            }
            String wording = question.matches("(?i)^(?:who|what|when|where|why|which|how|does|do|can|is|are)\\b.*[\\p{L}\\d]$")
                    ? question + "?" : question;
            String input = focus.length() == 0 ? wording : new JSONObject().put("previously_cited", focus)
                    .put("current_question", wording).toString();
            run = model.generate(prefix, turns, input, timer, progress);
            shown = RecipeAnswer.render(run.getString("raw"), evidence, question);
            if (RecipeAnswer.UNKNOWN.equals(shown) && focus.length() == 1) {
                String id = focus.keys().next();
                shown = "I can’t confirm that detail from the recipe. The passage from your last answer says:\n["
                        + id + "] " + focus.getString(id);
            }
        }
        return run.put("displayed", shown).put("shown_ms", SystemClock.elapsedRealtime() - start);
    }
}
