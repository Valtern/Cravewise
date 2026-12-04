package dev.cravewise.recipeqa;

import android.os.SystemClock;
import android.text.TextUtils;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.*;

/** One selected recipe and applied search. Only completed, displayed answers enter history. */
final class RecipeChat {
    static final Pattern CITATION = Pattern.compile("\\[(S[1-9]\\d*|I\\d*|G[1-9]|[BPDR])\\]");
    private static final Pattern AMOUNT = Pattern.compile("(?i)\\b(?:how (?:much|many)|what (?:amount|quantity|measure))"
            + "(?:\\s+(?:cups?|grams?|ounces?|tablespoons?|teaspoons?|pounds?))?\\s+(?:of\\s+)?(?:the\\s+)?(.+)");
    private static final Pattern INGREDIENT_IDENTITY = Pattern.compile("(?i)\\b(?:which|what (?:kind|type|sort) of)\\s+(.+)");
    private static final Pattern CLAIM = Pattern.compile("^((?:\\[S[1-9]\\d{0,2}\\]){1,3}) ([^\\[\\]\\r\\n]{2,400}\\.)$");
    private static final Pattern QUALIFIER = Pattern.compile("\\b(?:not|never|optional\\w*|only|until|unless|cover|uncover)\\b");
    private static final Pattern MEASURE = Pattern.compile("(?<!\\p{L})\\d+(?:[.,]\\d+)?\\s*(?:seconds?|minutes?|hours?|°\\s*[cf]|[cf]\\b|degrees?\\b|grams?|kg|ml|cups?|tablespoons?|teaspoons?)\\b");
    private static final String PARTS = "(?i)(?:,?\\s+(?:and(?: also)?|also)|,)\\s+(?=(?:how|when|what|which|where|why|"
            + "can|could|should|would|will|do|does|is|are|(?:still )?(?:stay|fit|meet|pass))\\b)"
            + "|\\s+(?=without\\b[^?;]*\\b(?:budget|cost|filters?)\\b)|[?;]\\s*";
    private static final Pattern SOURCE_REQUEST = Pattern.compile(
            "(?i)\\b(?:according to (?:the|this) (?:recipe|source)|as written|"
            + "original (?:recipe|amount|quantity)|(?:is|are) in (?:this|the) recipe|"
            + "(?:the|this) (?:recipe|source) (?:say|state|specify|call for|give|list|recommend|guarantee)\\w*|"
            + "what (?:does|did) (?:the|this) (?:recipe|source) (?:say|state|specify|call for|give|list|recommend))\\b");
    private static final Pattern HYPOTHETICAL = Pattern.compile("(?i)\\b(?:what if|(?:better|rather) than|"
            + "(?:would|could)\\b[^?.]*\\b(?:work|change|affect)|without|double|triple|halve|scale)\\b");
    private static final Pattern UNQUALIFIED_ASSENT = Pattern.compile("(?i)^(?:yes|sure|absolutely|of course|correct|definitely)[.!?]+$");
    private static final Pattern TOPIC_CHANGE = Pattern.compile(
            "(?i)^(?:new (?:topic|question)|switch(?:ing)? (?:topics?|to)|(?:now|next) (?:about|for)|"
            + "separate question|unrelated(?: question)?|moving on(?: to)?|let['’]s talk about)\\b[,:.!? ]*");
    private static final Pattern SAFETY_FOLLOW = Pattern.compile(
            "(?i)^(?:(?:so|but|then|and)[, ]+)*(?:why(?: not)?[?.! ]*$|"
            + "(?:(?:how long|what temperature)(?: (?:would|will|does) (?:it|that) (?:take|need))?)[?.! ]*$|"
            + "is (?:it|that) (?:still |then )?(?:fine|okay|ok|edible)\\b|"
            + "(?:what if|even if) (?:it|they) (?:still )?(?:smells?|looks?)\\b|"
            + "(?:what (?:about|if)|even if|how about|(?:can|could|should|would) i|how long (?:do|should|would) i)\\b[^?.!]*?"
            + "\\b(?:eat|serve|keep|heat|cool|cook|boil|use|drink|taste) (?:it|them|that|those|this)"
            + "(?=[?.!, ]*$|[, ]+(?:again|longer|more|less|further|until|even|if|with|at|for|now|cold|hot)\\b))");
    // This changes presentation and context, never whether an ordinary message can get an answer.
    private static final Pattern SMALL_TALK = Pattern.compile("(?i)^(?:(?:hi|hey|hello|thanks?|thank you|bye|good (?:morning|evening|night))\\b|(?:you(?:['’]re| are)|that (?:was|did)|this (?:was|is)) .{0,25}(?:helpful|useless|help|answer|frustrat)|(?:who are you|how are you|let['’]s cook|can we cook together)\\b)");
    private static final Pattern REFERS_BACK = Pattern.compile("(?i)\\b(?:it|them|that|those|this swap|the swap|the (?:taste|texture|flavou?r|difference)|what would change)\\b");
    private static final String NEED_STEP = "Which step or ingredient do you mean in this recipe?";
    private static final String NO_REPLY = "I couldn’t give a reliable answer to that.";
    private static final String ORIGINAL = "Pantry matches, dietary filters and cost estimates apply to the original recipe. This change has not been checked.";
    final JSONObject meal, prefix, evidence;
    private final RecipePassages passages;
    private final List<Turn> history = new ArrayList<>();
    private Turn pending;
    private String safetyContext;

    private static final class Turn {
        final String question, shown, ingredient, topic, context;
        final RecipePassages.Passage passage;
        final boolean change, conversation;

        Turn(String question, String shown, RecipePassages.Passage passage, String ingredient,
             String topic, String context, boolean change, boolean conversation) {
            this.question = question;
            this.shown = shown;
            this.passage = passage;
            this.ingredient = ingredient;
            this.topic = topic;
            this.context = context;
            this.change = change;
            this.conversation = conversation;
        }
    }

    synchronized String preflight(String question) throws JSONException {
        if (RecipeAnswer.directive(prefix.toString())) return RecipeAnswer.INSTRUCTION_WARNING;
        String reply = RecipeAnswer.preflight(question, meal);
        if (reply == null && safetyContext != null && SAFETY_FOLLOW.matcher(RecipeAnswer.normalized(question)).find())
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
        if (finished == null || !finished.question.equals(q) || !finished.shown.equals(shown)) return;
        if (RecipeAnswer.FOOD_SAFETY.equals(shown) || RecipeAnswer.DIET_SAFETY.equals(shown)) {
            safetyContext = shown;
            return;
        }
        if (RecipeAnswer.preflight(q, meal) != null || RecipeAnswer.INSTRUCTION_WARNING.equals(shown)) return;
        if (TOPIC_CHANGE.matcher(RecipeAnswer.normalized(q)).find()) {
            history.clear();
            safetyContext = null;
        } else if ((!finished.conversation && !finished.context.isEmpty()) || finished.ingredient != null) {
            safetyContext = null;
        }
        if (!finished.context.isEmpty() || finished.change || finished.ingredient != null) {
            history.add(finished);
            if (history.size() > 4) history.remove(0);
        }
    }

    private synchronized List<Turn> completedTurns() {
        pending = null;
        return new ArrayList<>(history);
    }

    private synchronized JSONObject result(JSONObject run, String question, String shown,
                                           RecipePassages.Passage passage, String ingredient,
                                           String topic, String context, boolean change, long start)
            throws JSONException {
        if (Thread.currentThread().isInterrupted()) throw new CancellationException();
        assert passage == null || shown.contains("[" + passage.id + "]");
        assert ingredient == null || evidence.has(ingredient);
        pending = new Turn(question, shown, passage, ingredient, topic, context, change,
                "conversation".equals(run.optString("answer_kind")));
        return run.put("displayed", shown).put("shown_ms", SystemClock.elapsedRealtime() - start);
    }

    private JSONObject result(JSONObject run, String question, String shown, String ingredient, long start)
            throws JSONException {
        return result(run, question, shown, null, ingredient, question, "", false, start);
    }

    private static String fields(String question) {
        String q = RecipePassages.lower(question);
        if (!RecipePassages.ALTERNATIVE.matcher(q).find() && !HYPOTHETICAL.matcher(q).find()
                && q.matches(".*\\b(?:recommend(?:ed|ation)|suitab(?:le|ility)|good fit|fits? (?:me|my (?:needs|preferences|search))|"
                + "right for me|why (?:did (?:you|it|the search) (?:pick|choose|select|suggest|show|return|recommend)|"
                + "(?:was|is) (?:this|the) (?:recipe|dish) (?:chosen|selected|suggested|shown|returned))"
                + "|why this recipe(?: (?:was |is )?(?:chosen|selected))?[?.! ]*$)\\b.*"))
            return "RDPB";
        String result = "";
        if (q.matches(".*\\b(?:budget|costs?|prices?|afford\\w*|checkout|spend|expensive|cheap\\w*|"
                + "(?:under|within|over) (?:my|the) (?:limit|cap))\\b.*")
                || q.matches(".*(?:NT\\$|[$€¥£]).*")) result += "B";
        if (q.matches(".*\\b(?:missing ingredients|what (?:am i|are we) missing|what(?:'s| is) missing|"
                + "which ingredients (?:am i|are we) missing|pantry|buy|shopping|pick up|on hand|need to get|already have|do i have|"
                + "(?:without|don['’]t have) .+? (?:on hand|in (?:my|the) cupboard))\\b.*")) result += "P";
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
        // The Budget citation opens the full line-item ledger in Flutter.
        if ("B".equals(id)) {
            int ledger = text.indexOf(" Price evidence: ");
            if (ledger >= 0) text = text.substring(0, ledger);
        }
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
            throws JSONException {
        if (raw.length() > 1500 || RecipeAnswer.directive(raw) || raw.trim().split("\n").length > 4)
            raw = "";
        Map<RecipePassages.Passage, Set<String>> lines = new LinkedHashMap<>();
        Set<RecipePassages.Passage> answered = new LinkedHashSet<>();
        for (String line : raw.trim().split("\n")) {
            Matcher claim = CLAIM.matcher(line);
            if (!claim.matches()) continue;
            String prose = claim.group(2);
            String normalized = comparable(prose);
            if (RecipeAnswer.unsafeProse(normalized) || RecipeAnswer.protectedFact(normalized)) continue;
            List<RecipePassages.Passage> verified = verified(prose, claim.group(1), selected);
            if (verified.isEmpty()) continue;
            StringBuilder ids = new StringBuilder();
            for (RecipePassages.Passage passage : verified)
                if (ids.indexOf("[" + passage.id + "]") < 0) ids.append("[").append(passage.id).append("]");
            lines.computeIfAbsent(verified.get(0), key -> new LinkedHashSet<>()).add(prose + " " + ids);
            answered.addAll(verified);
        }

        List<String> answer = new ArrayList<>();
        boolean explanation = RecipePassages.REASON.matcher(question).find()
                && selected.stream().anyMatch(RecipePassages::explains);
        if (lines.isEmpty() && !RecipePassages.directInstruction(question) && !RecipePassages.namedStep(question) && !explanation)
            answer.add(RecipeAnswer.UNKNOWN);
        boolean quoting = false;
        for (RecipePassages.Passage passage : selected) {
            if (RecipeAnswer.unsafeProse(passage.text)) continue;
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

    // A follow-up can reverse the cause and effect in a reference while repeating
    // its vocabulary. Compare complete assertions against individual source
    // sentences, never against a combined bag of words or conversational history.
    private static String referenceExplanation(String reply, String reference) {
        List<String> supportedSentences = new ArrayList<>();
        for (String sentence : reply.split("(?<=[.!?])\\s+")) {
            for (String source : reference.split("(?<=[.!?])\\s+")) {
                if (supported(sentence, source)) {
                    supportedSentences.add(sentence);
                    break;
                }
            }
        }
        return supportedSentences.isEmpty() ? null : TextUtils.join(" ", supportedSentences);
    }

    JSONObject answer(String question, LocalModel model, ScheduledExecutorService timer,
                      LocalModel.Progress progress) throws Exception {
        return answer(question, (recipe, turns, input) -> model.generate(recipe, turns, input, timer, progress));
    }

    interface Generator {
        JSONObject generate(String recipe, JSONArray turns, String input) throws Exception;
    }

    private static JSONArray modelHistory(List<Turn> turns) throws JSONException {
        JSONArray result = new JSONArray();
        for (Turn turn : turns.subList(Math.max(0, turns.size() - 3), turns.size())) {
            if (turn.context.isEmpty() || turn.topic.length() > 300 || turn.context.length() > 600) continue;
            result.put(new JSONObject().put("question", turn.question).put("shown", turn.context));
        }
        return result;
    }

    JSONObject answer(String question, Generator generator) throws Exception {
        long start = SystemClock.elapsedRealtime();
        JSONObject run = new JSONObject();
        List<Turn> completed = completedTurns();
        String shown = preflight(question);
        if (shown != null) return result(run, question, shown, null, start);
        String current = TOPIC_CHANGE.matcher(RecipeAnswer.normalized(question)).replaceFirst("");
        // A leading source attribution belongs to the question after its comma.
        current = RecipePassages.SOURCE_LEAD.matcher(current).replaceFirst("$1 ");
        if (current.isEmpty()) return result(run, question, NEED_STEP, null, start);
        if (TOPIC_CHANGE.matcher(RecipeAnswer.normalized(question)).find()) completed.clear();

        Turn prior = null;
        for (Turn turn : completed)
            if (!turn.conversation && (turn.change || !turn.context.isEmpty() || turn.passage != null || turn.ingredient != null)) prior = turn;
        boolean continuingChange = prior != null && prior.change && REFERS_BACK.matcher(current).find();
        RecipePassages.Passage focus = prior == null ? null : prior.passage;
        Set<String> fields = new LinkedHashSet<>();
        List<String> amounts = new ArrayList<>(), open = new ArrayList<>(), source = new ArrayList<>();
        boolean change = false;
        for (String part : current.split(PARTS)) {
            part = part.trim();
            if (part.isEmpty()) continue;
            boolean hypothetical = RecipePassages.ALTERNATIVE.matcher(part).find() || HYPOTHETICAL.matcher(part).find();
            change |= hypothetical;
            String requested = fields(part);
            if (!requested.isEmpty()) {
                for (int i = 0; i < requested.length(); i++) fields.add(requested.substring(i, i + 1));
                change |= part.matches("(?i).*\\b(?:if|with|without)\\b.*");
                continue;
            }
            boolean explicitSource = SOURCE_REQUEST.matcher(part).find() || RecipePassages.namedStep(part)
                    || RecipePassages.follows(part) || RecipePassages.overview(part)
                    || !hypothetical && RecipePassages.asksAfterEvent(part);
            boolean original = explicitSource || !hypothetical;
            boolean timing = RecipePassages.asksTiming(part);
            boolean gap = RecipePassages.unsupportedDetail(part);
            Matcher amount = AMOUNT.matcher(part);
            if (original && !timing && !gap && amount.find()
                    && !amount.group(1).matches("(?i)^(?:ways?|ideas?|options?|alternatives?)\\b.*")) {
                String subject = amount.group(1);
                String quantity = passages.ingredientAmount(subject);
                if (quantity == null && prior != null && prior.ingredient != null
                        && subject.matches("(?i)^(?:it|that|them)\\b.*"))
                    quantity = cited(prior.ingredient, evidence.getString(prior.ingredient));
                if (quantity != null || explicitSource || !continuingChange)
                    amounts.add(quantity == null ? RecipeAnswer.UNKNOWN : quantity);
                else open.add(part);
                continue;
            }
            Matcher identity = INGREDIENT_IDENTITY.matcher(part);
            if (explicitSource && !timing && identity.find()) {
                String named = passages.ingredientAmount(identity.group(1));
                if (named != null) {
                    amounts.add(named);
                    continue;
                }
            }
            if (explicitSource || gap || original && !continuingChange && timing
                    || original && (RecipePassages.directInstruction(part) || RecipePassages.REASON.matcher(part).find())
                        && !passages.select(part, focus).passages.isEmpty()) {
                source.add(part);
            } else {
                open.add(part);
            }
        }

        List<String> answer = new ArrayList<>();
        String topic = current, context = "", guide = null;
        String cooking = TextUtils.join("? ", source);
        if (!open.isEmpty()) {
            topic = open.size() == 1 && source.isEmpty() && fields.isEmpty() && amounts.isEmpty()
                    ? current : TextUtils.join("? ", open);
            boolean swap = RecipePassages.ALTERNATIVE.matcher(topic).find();
            boolean follow = continuingChange && !swap && !TOPIC_CHANGE.matcher(current).find();
            boolean conversation = SMALL_TALK.matcher(topic).find()
                    && !swap && !passages.mentionsIngredient(topic) && !RecipePassages.REASON.matcher(topic).find();
            JSONObject input = new JSONObject().put("mode", conversation ? "conversation" : "advice")
                    .put("current_question", topic);
            if (!conversation) {
                String earlier = follow ? prior.topic : "";
                JSONArray ingredients = passages.ingredientContext(topic, earlier);
                input.put("relevant_ingredients", ingredients);
                if (follow) input.put("previous_cooking_question", earlier);
                guide = passages.guideFor(topic, earlier);
                if (guide != null) input.put("cooking_reference", passages.guideText(guide));
                if (!follow && !swap && ingredients.length() == 0)
                    input.put("relevant_passages", RecipePassages.json(passages.adviceContext(topic, focus)));
            }
            // The proposed swap is already supplied for a follow-up. Replaying
            // speculative prose as well can turn an earlier guess into a premise.
            JSONArray turns = conversation || follow ? new JSONArray() : modelHistory(completed);
            run = generator.generate(meal.getString("name"), turns, input.toString());
            String reply = RecipeAnswer.openReply(run.optString("raw"));
            if (follow && guide != null && reply != null)
                reply = referenceExplanation(reply, passages.guideText(guide));
            if (reply != null && (conversation || !UNQUALIFIED_ASSENT.matcher(reply).matches())) {
                if (conversation) run.put("answer_kind", "conversation");
                else run.put("advice", reply);
                context = reply;
            }
            if (!context.isEmpty()) answer.add(context);
            else if (guide == null) answer.add(NO_REPLY);
            if (guide != null) {
                String reference = passages.guideText(guide);
                if (context.isEmpty()) {
                    answer.add(cited(guide, reference));
                    context = reference;
                } else run.put("reference_id", guide);
            }
            if (!conversation && follow && !context.isEmpty()) {
                change = true;
                topic = prior.topic;
            }
        }

        if (change && (run.has("advice") || guide != null)) {
            String original = passages.ingredientSources(topic);
            if (!original.isEmpty()) answer.add(original);
            if (fields.isEmpty() && amounts.isEmpty() && source.isEmpty()) answer.add(ORIGINAL);
        }
        RecipePassages.Passage anchor = null;
        if (!source.isEmpty()) {
            RecipePassages.Selection selection = passages.select(cooking, focus);
            List<RecipePassages.Passage> selected = selection.passages;
            if (selected.isEmpty()) {
                answer.add(selection.ambiguous || focus == null && RecipePassages.needsReferent(cooking)
                        ? NEED_STEP : RecipeAnswer.UNKNOWN);
            } else {
                String raw = "";
                if (open.isEmpty() && !RecipePassages.namedStep(cooking)) {
                    JSONObject input = new JSONObject().put("relevant_passages", RecipePassages.json(selected))
                            .put("current_question", cooking);
                    run = generator.generate(meal.getString("name"), modelHistory(completed), input.toString());
                    run.remove("advice");
                    run.remove("answer_kind");
                    raw = run.optString("raw");
                }
                shown = cookingAnswer(raw, selected, cooking);
                if (selection.missing && RecipePassages.overview(cooking)) {
                    shown += "\n\nThese are the first instructions. Ask what happens next to continue.";
                    anchor = selected.get(selected.size() - 1);
                } else if (selection.ambiguous) shown += "\n\n" + NEED_STEP;
                else if (selection.missing && !shown.contains(RecipeAnswer.UNKNOWN)) shown += "\n\n" + RecipeAnswer.UNKNOWN;
                else if (!shown.startsWith(RecipeAnswer.UNKNOWN)) {
                    RecipePassages.Passage last = selected.get(selected.size() - 1);
                    if (selected.stream().allMatch(passage -> passage.id.equals(last.id))) anchor = last;
                }
                if (anchor != null && !shown.contains("[" + anchor.id + "]")) anchor = null;
                if (context.isEmpty() && !shown.startsWith(RecipeAnswer.UNKNOWN)) {
                    topic = cooking;
                    context = shown;
                }
                answer.add(shown);
            }
        }

        if ((change || continuingChange) && (!fields.isEmpty() || !amounts.isEmpty() || !source.isEmpty())
                || prior != null && prior.change && !fields.isEmpty()) answer.add(ORIGINAL);
        answer.addAll(amounts);
        for (String id : fields) answer.add(evidence.has(id) ? cited(id, evidence.getString(id)) : RecipeAnswer.UNKNOWN);
        String ingredient = amounts.size() == 1 ? singleIngredient(amounts.get(0))
                : fields.contains("P") && !fields.contains("R") && !change && !continuingChange ? missingIngredient() : null;
        if (context.isEmpty() && ingredient != null && amounts.size() == 1) {
            topic = current;
            context = amounts.get(0);
        }
        if (answer.isEmpty()) answer.add(RecipeAnswer.UNKNOWN);
        return result(run, question, TextUtils.join("\n\n", new LinkedHashSet<>(answer)),
                anchor, ingredient, topic, context, change && anchor == null && ingredient == null, start);
    }
}
