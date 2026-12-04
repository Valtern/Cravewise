package dev.cravewise.recipeqa;

import android.os.SystemClock;
import android.text.TextUtils;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ScheduledExecutorService;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.*;

/** One selected recipe and applied search. Only completed, displayed answers enter history. */
final class RecipeChat {
    static final Pattern CITATION = Pattern.compile("\\[(S[1-9]\\d*|I\\d*|[BPDR])\\]");
    private static final Pattern REFERENCE = Pattern.compile("(?i)\\b(it|that|them|those|this|then|next|afterwards)\\b");
    private static final Pattern AMOUNT = Pattern.compile("(?i)\\b(?:how (?:much|many)|(?:amount|quantity) of)\\b");
    private static final Pattern CLAIM = Pattern.compile("^((?:\\[S[1-9]\\d{0,2}\\]){1,3}) ([^\\[\\]\\r\\n]{2,400}\\.)$");
    private static final Pattern QUALIFIER = Pattern.compile("\\b(?:not|never|optional\\w*|only|until|unless|cover|uncover)\\b");
    private static final Pattern MEASURE = Pattern.compile("(?<!\\p{L})\\d+(?:[.,]\\d+)?\\s*(?:seconds?|minutes?|hours?|°\\s*[cf]|[cf]\\b|degrees?\\b|grams?|kg|ml|cups?|tablespoons?|teaspoons?)\\b");
    private static final String PARTS = "(?i)\\s+(?:and|also)\\s+(?=(?:how|when|what|which|where)\\b)|[?;]\\s*";
    private static final String NEED_STEP = "Which step or ingredient do you mean in this recipe?";
    final JSONObject meal, prefix, evidence;
    private final RecipePassages passages;
    private final List<Turn> history = new ArrayList<>();
    private Turn pending;
    private String safetyContext;

    private static final class Turn {
        final String question, shown, ingredient;
        final RecipePassages.Passage passage;

        Turn(String question, String shown, RecipePassages.Passage passage, String ingredient) {
            this.question = question;
            this.shown = shown;
            this.passage = passage;
            this.ingredient = ingredient;
        }
    }

    synchronized String preflight(String question) throws JSONException {
        if (RecipeAnswer.directive(prefix.toString())) return RecipeAnswer.INSTRUCTION_WARNING;
        String reply = RecipeAnswer.preflight(question, meal);
        if (reply == null && safetyContext != null && RecipeAnswer.normalized(question).matches(
                "(?i)^(?:(?:so|but|then)[, ]+)?(?:what (?:about|if)|even if|should I|can I|could I|is it|is that|what now|why|how long|what temperature|how about)\\b.*"))
            return safetyContext;
        return reply;
    }

    RecipeChat(JSONObject meal, JSONObject response) throws JSONException {
        this.meal = meal;
        prefix = RecipeAnswer.prompt("", meal, response);
        prefix.remove("question");
        evidence = new JSONObject(meal.getJSONObject("evidence").toString());
        prefix.put("evidence", new JSONObject(evidence.toString()));
        passages = new RecipePassages(evidence);
        String status = response.getString("status");
        String ranking = status.equals("semantic") ? "The catalog ordered eligible recipes by relevance to the craving."
                : status.equals("source_title") ? "The search matched a catalog title."
                : "The catalog did not confirm a specific craving match.";
        if (!evidence.has("R")) evidence.put("R", "This recipe passed the applied search constraints. " + ranking);
    }

    synchronized void complete(String q, String shown) throws JSONException {
        Turn finished = pending;
        pending = null;
        if (RecipeAnswer.FOOD_SAFETY.equals(shown) || RecipeAnswer.DIET_SAFETY.equals(shown)) {
            safetyContext = shown;
            return;
        }
        if (RecipeAnswer.preflight(q, meal) != null || RecipeAnswer.INSTRUCTION_WARNING.equals(shown)
                || finished == null || !finished.question.equals(q) || !finished.shown.equals(shown)) return;
        history.add(finished);
        if (history.size() > 4) history.remove(0);
        if (finished.passage != null || finished.ingredient != null || !fields(q).isEmpty()) safetyContext = null;
    }

    private synchronized List<Turn> completedTurns() {
        pending = null;
        return new ArrayList<>(history);
    }

    private synchronized JSONObject result(JSONObject run, String question, String shown,
                                           RecipePassages.Passage passage, String ingredient, long start)
            throws JSONException {
        assert passage == null || shown.contains("[" + passage.id + "]");
        assert ingredient == null || evidence.has(ingredient);
        pending = new Turn(question, shown, passage, ingredient);
        return run.put("displayed", shown).put("shown_ms", SystemClock.elapsedRealtime() - start);
    }

    private static String fields(String question) {
        String q = RecipePassages.lower(question);
        if (q.matches(".*\\b(?:recommend(?:ed|ation)?|suitab(?:le|ility)|good fit|fits? (?:my|me)|right for me|why this recipe)\\b.*"))
            return "RDPB";
        String result = "";
        if (q.matches(".*\\b(?:budget|costs?|prices?|afford\\w*|checkout|spend|expensive|cheap\\w*)\\b.*")
                || q.matches(".*(?:NT\\$|[$€¥£]).*")) result += "B";
        if (q.matches(".*\\b(?:missing|pantry|buy|shopping|pick up|on hand|need to get|already have)\\b.*")) result += "P";
        if (q.matches(".*\\b(?:diet\\w*|filters?|vegan|vegetarian|gluten.free|dairy.free|excluded ingredients)\\b.*")) result += "D";
        if (result.isEmpty() && q.matches(".*\\b(?:ingredient list|list of ingredients|(?:which|what) ingredients|list (?:the )?ingredients)\\b.*"))
            result = "I";
        return result;
    }

    private static String singleIngredient(String shown) {
        Matcher refs = CITATION.matcher(shown);
        if (!refs.find() || !refs.group(1).matches("I[1-9]\\d?")) return null;
        String id = refs.group(1);
        return refs.find() ? null : id;
    }

    private String missingIngredient() {
        Matcher missing = Pattern.compile("(?:^|\\. )Still needed: (.+?)\\. Pantry quantities are unverified\\.")
                .matcher(evidence.optString("P"));
        if (!missing.find()) return null;
        for (int i = 1; evidence.has("I" + i); i++) {
            String id = "I" + i, item = evidence.optString(id);
            int measure = item.indexOf(" (");
            if (measure > 0 && item.substring(0, measure).equals(missing.group(1))) return id;
        }
        return null;
    }

    private static String cited(String id, String text) {
        return "[" + id + "] " + text;
    }

    private static String comparable(String value) {
        return RecipePassages.lower(value).replaceFirst("^\\d+[.)]\\s+", "")
                .replaceAll("\\b(?:pat|blot)\\b(?=[^.]{0,50}\\bdry\\b)", "press")
                .replaceAll("\\bagainst\\b(?=[^.]{0,50}\\bdry\\b)", "with")
                .replaceAll("\\b(?:covered|covering)\\b", "cover")
                .replaceAll("\\b(?:uncovered|uncovering)\\b", "uncover")
                .replaceAll("^after uncover,? +", "uncover and ")
                .replaceAll("\\ban additional\\b", "a further")
                .replaceAll("\\b(?:take off|remove) (?:the |its )?(?:lid|cover)\\b", "uncover");
    }

    private static boolean supported(String claim, String source) {
        String text = comparable(source), prose = comparable(claim);
        if (text.replaceFirst("[.!?]$", "").equals(prose.replaceFirst("[.!?]$", ""))) return true;
        Matcher qualifiers = QUALIFIER.matcher(text);
        while (qualifiers.find())
            if (!Pattern.compile("\\b" + qualifiers.group() + "\\b").matcher(prose).find()) return false;
        Matcher measures = MEASURE.matcher(text);
        while (measures.find())
            if (!prose.replace(" ", "").contains(measures.group().replace(" ", ""))) return false;
        return RecipeAnswer.supported(prose, text);
    }

    private static List<RecipePassages.Passage> verified(String prose, String ids,
            List<RecipePassages.Passage> selected) {
        List<RecipePassages.Passage> matches = new ArrayList<>();
        for (RecipePassages.Passage passage : selected)
            if (ids.contains("[" + passage.id + "]") && supported(prose, passage.text)) matches.add(passage);
        if (!matches.isEmpty()) return matches;
        // An unambiguous exact quote can repair a misnumbered citation within this turn's evidence.
        String exact = RecipePassages.lower(prose).replaceFirst("[.!?]$", "");
        for (RecipePassages.Passage passage : selected)
            if (RecipePassages.lower(passage.text).replaceFirst("^\\d+[.)]\\s+", "")
                    .replaceFirst("[.!?]$", "").equals(exact)) matches.add(passage);
        if (matches.size() == 1) return matches;
        matches.clear();
        // Each clause of a composed instruction must be supported in recipe order.
        String[] clauses = prose.split("(?i)[,;]\\s*|\\s+(?:and then|and|then)\\s+");
        if (clauses.length < 2) return matches;
        int last = -1;
        for (String clause : clauses) {
            int match = -1;
            for (int i = Math.max(0, last); i < selected.size(); i++) {
                RecipePassages.Passage passage = selected.get(i);
                if (ids.contains("[" + passage.id + "]") && supported(clause, passage.text)) {
                    match = i;
                    break;
                }
            }
            if (match < 0) return Collections.emptyList();
            if (match != last) matches.add(selected.get(match));
            last = match;
        }
        return matches;
    }

    private static String cookingAnswer(String raw, List<RecipePassages.Passage> selected, String question)
            throws Exception {
        if (raw.length() > 1500 || RecipeAnswer.directive(raw) || raw.trim().split("\n").length > 4)
            return RecipeAnswer.UNKNOWN;
        Map<RecipePassages.Passage, Set<String>> lines = new LinkedHashMap<>();
        Set<RecipePassages.Passage> answered = new LinkedHashSet<>();
        for (String line : raw.trim().split("\n")) {
            Matcher claim = CLAIM.matcher(line);
            if (!claim.matches()) continue;
            String prose = claim.group(2);
            List<RecipePassages.Passage> verified = verified(prose, claim.group(1), selected);
            if (verified.isEmpty()) continue;
            StringBuilder ids = new StringBuilder();
            for (RecipePassages.Passage passage : verified)
                if (ids.indexOf("[" + passage.id + "]") < 0) ids.append("[").append(passage.id).append("]");
            JSONObject sources = RecipePassages.json(verified);
            for (Iterator<String> keys = sources.keys(); keys.hasNext();) {
                String id = keys.next();
                sources.put(id, comparable(sources.getString(id)));
            }
            String check = RecipeAnswer.render(ids + " " + comparable(prose), sources, "");
            if (RecipeAnswer.FOOD_SAFETY.equals(check)) return check;
            if (!check.equals(comparable(prose) + " " + ids)) continue;
            lines.computeIfAbsent(verified.get(0), key -> new LinkedHashSet<>()).add(prose + " " + ids);
            answered.addAll(verified);
        }

        List<String> answer = new ArrayList<>();
        if (lines.isEmpty() && !RecipePassages.directInstruction(question)) answer.add(RecipeAnswer.UNKNOWN);
        boolean quoting = false;
        for (RecipePassages.Passage passage : selected) {
            if (lines.containsKey(passage)) {
                answer.addAll(lines.get(passage));
                quoting = false;
            } else if (!answered.contains(passage)) {
                String quote = cited(passage.id, passage.text);
                if (quoting) answer.set(answer.size() - 1, answer.get(answer.size() - 1) + "\n" + quote);
                else answer.add("From the recipe\n" + quote);
                quoting = true;
            }
        }
        return answer.isEmpty() ? RecipeAnswer.UNKNOWN : TextUtils.join("\n\n", answer);
    }

    JSONObject answer(String question, LocalModel model, ScheduledExecutorService timer,
                      LocalModel.Progress progress) throws Exception {
        return answer(question, (recipe, turns, input) -> model.generate(recipe, turns, input, timer, progress));
    }

    interface Generator {
        JSONObject generate(String recipe, JSONArray turns, String input) throws Exception;
    }

    JSONObject answer(String question, Generator generator) throws Exception {
        long start = SystemClock.elapsedRealtime();
        JSONObject run = new JSONObject();
        List<Turn> completed = completedTurns();
        Turn prior = completed.isEmpty() ? null : completed.get(completed.size() - 1);
        String shown = preflight(question);
        if (shown != null) return result(run, question, shown, null, null, start);
        shown = RecipeAnswer.namedIngredientAmount(question, evidence);
        if (shown != null && (fields(question).isEmpty() || question.split(PARTS).length == 1))
            return result(run, question, shown, null, singleIngredient(shown), start);
        shown = null;

        boolean reference = REFERENCE.matcher(question).find();
        String facts = fields(question);
        if (facts.isEmpty() && reference && AMOUNT.matcher(question).find() && prior != null
                && prior.ingredient != null && question.matches("(?i).*\\b(?:of (?:it|that|them)|(?:does|did) the recipe call for)\\b.*"))
            return result(run, question, cited(prior.ingredient, evidence.getString(prior.ingredient)),
                    null, prior.ingredient, start);

        String cooking = question;
        List<String> amounts = new ArrayList<>();
        List<String> parts = new ArrayList<>();
        // In mixed requests, only the cooking portion goes to the model.
        for (String part : question.split(PARTS)) {
            String amount = RecipeAnswer.namedIngredientAmount(part, evidence);
            if (amount != null) amounts.add(amount);
            else if (fields(part).isEmpty() && !part.trim().isEmpty()) parts.add(part);
        }
        if (!facts.isEmpty() || !amounts.isEmpty()) cooking = TextUtils.join("? ", parts);
        RecipePassages.Passage focus = reference && prior != null ? prior.passage : null;
        if (reference && RecipePassages.lower(question).matches(".*\\b(?:earlier|original|first (?:question|answer))\\b.*")) {
            for (Turn turn : completed) if (turn.passage != null) { focus = turn.passage; break; }
        }
        RecipePassages.Selection selection = passages.select(cooking, focus);
        List<RecipePassages.Passage> selected = selection.passages;
        RecipePassages.Passage anchor = null;
        if (!selected.isEmpty()) {
            JSONArray turns = new JSONArray();
            for (Turn turn : completed) {
                String summary = turn.passage == null ? turn.shown : cited(turn.passage.id, turn.passage.text);
                if (summary.length() <= 600)
                    turns.put(new JSONObject().put("question", turn.question).put("shown", summary));
            }
            JSONObject input = new JSONObject().put("relevant_passages", RecipePassages.json(selected))
                    .put("current_question", cooking);
            run = generator.generate(meal.getString("name"), turns, input.toString());
            shown = cookingAnswer(run.getString("raw"), selected, cooking);
            if (RecipeAnswer.FOOD_SAFETY.equals(shown)) return result(run, question, shown, null, null, start);
            if (selection.missing && RecipePassages.overview(cooking)) {
                shown += "\n\nThese are the first instructions. Ask what happens next to continue.";
                anchor = selected.get(selected.size() - 1);
            } else if (selection.ambiguous) shown += "\n\n" + NEED_STEP;
            else if (selection.missing && !shown.contains(RecipeAnswer.UNKNOWN)) shown += "\n\n" + RecipeAnswer.UNKNOWN;
            else if (!shown.startsWith(RecipeAnswer.UNKNOWN)) {
                RecipePassages.Passage last = selected.get(selected.size() - 1);
                if (selected.size() == 1 || RecipePassages.lower(cooking).matches(".*\\b(?:before|after)\\b.*")
                        && selected.stream().allMatch(passage -> passage.id.equals(last.id)))
                    anchor = last;
            }
        } else if (!cooking.isEmpty()) {
            shown = selection.ambiguous || reference && focus == null && RecipePassages.needsReferent(cooking)
                    ? NEED_STEP : RecipeAnswer.UNKNOWN;
        }
        List<String> answer = new ArrayList<>();
        if (shown != null) answer.add(shown);
        answer.addAll(amounts);
        for (int i = 0; i < facts.length(); i++) {
            String id = facts.substring(i, i + 1);
            if (evidence.has(id)) answer.add(cited(id, evidence.getString(id)));
            else if (!answer.contains(RecipeAnswer.UNKNOWN)) answer.add(RecipeAnswer.UNKNOWN);
        }
        String ingredient = facts.indexOf('P') >= 0 && facts.indexOf('R') < 0 ? missingIngredient() : null;
        if (anchor == null && facts.isEmpty() && amounts.size() == 1 && cooking.isEmpty())
            ingredient = singleIngredient(amounts.get(0));
        return result(run, question, TextUtils.join("\n\n", answer), anchor, ingredient, start);
    }
}
