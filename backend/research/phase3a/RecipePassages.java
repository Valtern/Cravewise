package dev.cravewise.recipeqa;

import android.text.TextUtils;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONArray;
import org.json.JSONObject;

/** Ordered excerpts of one selected recipe. IDs always refer to the original catalog step. */
final class RecipePassages {
    static final Pattern TIME = Pattern.compile("(?i)\\b(?:seconds?|minutes?|hours?|until)\\b");
    private static final Pattern TEMPERATURE = Pattern.compile("(?i)(?:°\\s*[CF]|\\d\\s+(?:[CF]\\b|degrees?\\b))");
    private static final Pattern ASK_TIME = Pattern.compile("\\b(?:how (?:long|much longer)|how many (?:minutes?|seconds?|hours?)|(?:bake|cook\\w*|roast\\w*) time)\\b");
    private static final Pattern ASK_HEAT = Pattern.compile("\\b(?:temperature|how hot|(?:what|which) (?:heat|oven setting))\\b");
    private static final Pattern EXACT_TIME = Pattern.compile("\\b(?:how many (?:minutes?|seconds?|hours?)|exact (?:cook\\w* |bake |roast\\w* )?time|how long exactly)\\b");
    private static final Pattern STATED_TIME = Pattern.compile("(?i)\\b(?:\\d+(?:[.,]\\d+)?|an?|one|two|three|"
            + "four|five|six|seven|eight|nine|ten|half)\\s+(?:seconds?|minutes?|hours?)\\b");
    private static final Pattern FINISH = Pattern.compile("(?i)\\b(?:until|ready when|done when)\\b");
    static final Pattern ALTERNATIVE = Pattern.compile("(?i)\\b(?:instead|alternativ\\w*|substitut\\w*|replac\\w*|swap\\w*|omit\\w*|skip(?:ping)?|leave\\s+[^?.]{1,40}\\s+out|in place of|use [^?.]{1,70} for (?:the|my|your) [^?.]{1,45})\\b");
    static final Pattern REASON = Pattern.compile("(?i)\\b(?:why|what for|what(?:'s| is) the (?:point|purpose|reason)|what (?:does|do) .+? (?:do|add|contribute)|what difference)\\b");
    private static final Pattern EXPLANATION = Pattern.compile("(?i)\\b(?:so that|because|in order to|to (?:help|prevent|avoid|keep|ensure))\\b");
    private static final Pattern OUTCOME = Pattern.compile("\\b(?:crispy|crunchy|creamy|tender|fluffy|golden|sweet|spicy|texture)\\b");
    private static final Set<String> TIMING_WORDS = new LinkedHashSet<>(
            Arrays.asList("second", "minut", "hour", "finish", "heat", "cook", "until"));
    private static final Pattern GAP = Pattern.compile("(?i)\\b(?:calories?|nutrition facts|grams? of protein|"
            + "how many (?:servings?|people)|(?:serving|portion) size|total (?:cook\\w* )?time)\\b");
    private static final Pattern NEXT = Pattern.compile("^(?:(?:and |so )?then|(?:and |so )?what(?:['’]s)?\\b.*\\b(?:next|afterwards|do now|after (?:it|this|that)))(?: in (?:the|this) recipe)?[?.! ]*$");
    private static final Pattern START = Pattern.compile("^(?:where|how|what)\\b.*\\b(?:start|begin|first step|do first)\\b");
    private static final List<String> CARDINAL = Arrays.asList(
            "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(" "));
    private static final List<String> ORDINAL = Arrays.asList(
            "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(" "));
    private static final Pattern STEP = Pattern.compile("\\b(?:step|instruction)\\s+(?:number\\s+|#\\s*)?(\\d{1,3}|"
            + TextUtils.join("|", CARDINAL) + ")\\b(?![- ](?:one|two|three|four|five|six|seven|eight|nine)\\b)"
            + "|(?<![-\\w])(?:(" + TextUtils.join("|", ORDINAL) + ")|(\\d{1,3})(?:st|nd|rd|th))\\s+(?:step|instruction)\\b");
    private static final Pattern STEP_CLAIM = Pattern.compile(
            "\\b(?:steps?|instructions?)\\b.{0,35}\\b(?:say|says|said|tell|tells|mean|means|calls? for|asks? for)\\b"
            + "|\\b(?:according to|read|repeat|quote|explain) (?:the )?(?:step|instruction)\\b");

    static boolean asksForStepText(String text) { return STEP_CLAIM.matcher(lower(text)).find(); }

    private static String sourceStepId(Matcher step) {
        String cardinal = step.group(1);
        if (cardinal != null) {
            int index = CARDINAL.indexOf(cardinal);
            return "S" + (index < 0 ? Integer.parseInt(cardinal) : index + 1);
        }
        return "S" + (step.group(3) == null ? ORDINAL.indexOf(step.group(2)) + 1 : Integer.parseInt(step.group(3)));
    }
    static final Pattern SOURCE_LEAD = Pattern.compile("(?i)^(according to (?:the|this) (?:recipe|source)|as written),?\\s+");
    private static final Pattern THEN = Pattern.compile("(?i)(?:,\\s*|\\s+)(?:and\\s+)?then\\s+");
    private static final Pattern AFTER_EVENT = Pattern.compile("^what\\b.*\\b(?:happens?|comes?) after [\\p{L}].*");
    private static final Pattern SOURCE_NOTES = Pattern.compile("(?<=\\))\\. (?=Related forms:|Catalog )");
    private static final Pattern FORMS = Pattern.compile("(?:^|\\. )Related forms: (.+?)\\. Preparation and amounts differ");
    private static final Pattern LEADING_MEASURE = Pattern.compile(
            "^[\\d\\p{No}.,/⁄–— -]+\\s*(?:(?:cups?|tablespoons?|teaspoons?|pounds?|ounces?|"
            + "grams?|kilograms?|milliliters?|liters?|tbsp|tsp|lbs?|oz|kg|mg|ml|g|l|pinch(?:es)?|cloves?)\\b\\.?\\s*(?:of )?)?");
    private static final Set<String> COMMON = new LinkedHashSet<>(Arrays.asList((
            "a an the and or i me my we you your it its they them those these this that there is are am be was were "
            + "can could do does did should would will must need have has had of with in on into to for by at as from "
            + "how what which when where after before then next afterwards about recipe source says say call calls "
            + "use using much many long time temperature hot done ready know happens happen comes come make get "
            + "prepare preparation achieve want ingredient ingredients equipment tool supplies step remove set also "
            + "why reason purpose point instead swap substitute replace alternative option affect change difference "
            + "better still just only same way okay ok recommend exactly").split(" ")));

    static final class Passage {
        final String id, text;
        final Set<String> terms;

        Passage(String id, String text) {
            this.id = id;
            this.text = text;
            terms = words(text);
        }
    }

    static final class Selection {
        final List<Passage> passages;
        final boolean ambiguous, missing;

        Selection(List<Passage> passages, boolean ambiguous, boolean missing) {
            this.passages = bounded(passages);
            this.ambiguous = ambiguous;
            this.missing = missing || this.passages.size() < passages.size();
        }
    }

    private final Map<String, String[]> guides = new LinkedHashMap<>();
    private final List<Passage> ordered = new ArrayList<>();
    private final Map<String, Integer> frequency = new HashMap<>();
    private final Map<String, Ingredient> ingredients = new LinkedHashMap<>();

    private static final class Ingredient {
        final String source, context;
        final Set<String> names = new LinkedHashSet<>(), forms = new LinkedHashSet<>();

        Ingredient(String line, String source, int measure) {
            this.source = source;
            String authored = lower(source.substring(measure + 2, source.length() - 1)).split("[,;(]", 2)[0];
            addName(source.substring(0, measure));
            if (!authored.equals("quantity unspecified")) addName(LEADING_MEASURE.matcher(authored).replaceFirst(""));
            Matcher category = Pattern.compile("(?:^|\\. )Catalog category: ([^.]+)").matcher(line);
            String description = category.find() ? source + " (" + category.group(1) + ")" : source;
            Matcher aliases = Pattern.compile("(?:^|\\. )Catalog search names: ([^.]+)").matcher(line);
            if (aliases.find()) for (String alias : aliases.group(1).split(",\\s*")) addName(alias);
            Matcher related = FORMS.matcher(line);
            StringBuilder notes = new StringBuilder(description);
            if (related.find()) {
                notes.append(". Related forms: ").append(related.group(1)).append('.');
                for (String form : related.group(1).split(",\\s*")) forms.add(ingredientWords(form));
            }
            Matcher advice = Pattern.compile("(?:^|\\. )Catalog guidance for (.+?) Source: https?://\\S+").matcher(line);
            while (advice.find()) {
                String note = advice.group(1);
                if (notes.length() + note.length() < 560) notes.append(" Catalog guidance for ").append(note);
            }
            context = notes.toString();
        }

        private void addName(String name) {
            // Keep unqualified suffixes so a mention such as "pepper" can resolve to several ingredients.
            for (String term = ingredientWords(name); !term.isEmpty(); ) {
                names.add(term);
                int space = term.indexOf(' ');
                term = space < 0 ? "" : term.substring(space + 1);
            }
        }

        int match(String query) {
            return Math.max(prefixMatch(query, names), prefixMatch(query, forms));
        }
    }

    RecipePassages(JSONObject evidence) {
        for (int i = 1; evidence.has("G" + i); i++) {
            String id = "G" + i;
            String[] fields = evidence.optString(id).split("\n", -1);
            if (fields.length == 4 || fields.length == 6) guides.put(id, fields);
        }
        for (int i = 1; evidence.has("I" + i); i++) {
            String id = "I" + i, line = evidence.optString(id);
            String source = SOURCE_NOTES.split(line, 2)[0];
            int measure = source.indexOf(" (");
            if (measure > 0 && measure + 2 < source.length() && source.endsWith(")"))
                ingredients.put(id, new Ingredient(line, source, measure));
        }
        for (int i = 1; evidence.has("S" + i); i++) {
            String id = "S" + i;
            for (String line : evidence.optString(id).split("(?<=[.!?])\\s+")) {
                String text = line.trim();
                if (text.isEmpty() || text.startsWith("#")) continue;
                Passage passage = new Passage(id, text);
                ordered.add(passage);
                for (String term : passage.terms) frequency.merge(term, 1, Integer::sum);
            }
        }
    }

    private static String ingredientWords(String value) {
        return lower(value).replaceAll("[^\\p{L}]+", " ").trim()
                .replaceAll("\\b(\\p{L}{3,}o)es\\b", "$1")
                .replaceAll("\\b(\\p{L}{3,}[^s])s\\b", "$1");
    }

    private static int prefixMatch(String query, Set<String> phrases) {
        int length = 0;
        for (String phrase : phrases)
            if (!phrase.isEmpty() && (query.equals(phrase) || query.startsWith(phrase + " ")))
                length = Math.max(length, phrase.length());
        return length;
    }

    // At a given mention, the longest evidence name wins. Keep all equally specific matches.
    private List<String> ingredientMatches(String query) {
        List<String> matched = new ArrayList<>();
        int best = 0;
        for (Map.Entry<String, Ingredient> entry : ingredients.entrySet()) {
            int length = entry.getValue().match(query);
            if (length == 0 || length < best) continue;
            if (length > best) matched.clear();
            best = length;
            matched.add(entry.getKey());
        }
        return matched;
    }

    private Set<String> mentionedIngredients(String question) {
        Set<String> matches = new LinkedHashSet<>();
        List<List<String>> ambiguous = new ArrayList<>();
        String query = ingredientWords(question);
        while (!query.isEmpty()) {
            List<String> atStart = ingredientMatches(query);
            if (atStart.size() == 1) matches.add(atStart.get(0));
            else if (!atStart.isEmpty()) ambiguous.add(atStart);
            int end = atStart.isEmpty() ? query.indexOf(' ') : ingredients.get(atStart.get(0)).match(query);
            if (end < 0 || end == query.length()) break;
            query = query.substring(end + 1);
        }
        Set<String> resolved = new LinkedHashSet<>(matches);
        for (List<String> group : ambiguous)
            if (Collections.disjoint(group, matches)) resolved.addAll(group);
        return resolved;
    }

    String ingredientAmount(String subject) {
        String query = ingredientWords(subject);
        List<String> lines = new ArrayList<>();
        for (String id : ingredientMatches(query)) {
            Ingredient ingredient = ingredients.get(id);
            // A related form can resolve context, but cannot inherit an authored amount.
            if (prefixMatch(query, ingredient.forms) > prefixMatch(query, ingredient.names)) continue;
            lines.add("[" + id + "] " + ingredient.source);
        }
        if (lines.isEmpty()) return null;
        if (lines.size() > 1) lines.add(0, "That name matches more than one ingredient in the recipe.");
        return TextUtils.join("\n\n", lines);
    }

    private static boolean hasHeading(String heading, Set<String> words, String text, Set<String> terms) {
        return Character.UnicodeScript.of(heading.codePointAt(0)) == Character.UnicodeScript.HAN
                ? text.contains(heading) : terms.containsAll(words);
    }

    String guideFor(String question, String previous, String recipeTitle) {
        Set<String> terms = words(question);
        Set<String> history = words(previous);
        Set<String> title = words(recipeTitle);
        String best = null;
        int bestScore = 0;
        for (Map.Entry<String, String[]> entry : guides.entrySet()) {
            int score = 0;
            // Require a complete subject heading. Shared equipment or an
            // adjective alone cannot establish that a publication is relevant.
            for (String heading : entry.getValue()[0].split(" · ")) {
                String[] scoped = heading.split(" / ", 2);
                if (scoped.length == 2) {
                    Set<String> dish = words(scoped[0]);
                    if (!hasHeading(scoped[0], dish, recipeTitle, title)
                            && !hasHeading(scoped[0], dish, question, terms)
                            && !hasHeading(scoped[0], dish, previous, history)) continue;
                }
                String phrase = scoped[scoped.length - 1];
                Set<String> subject = words(phrase);
                if (subject.isEmpty()) continue;
                boolean inQuestion = hasHeading(phrase, subject, question, terms);
                // A previous ingredient can resolve "that oil", but a previous property
                // cannot turn a new texture question into a question about flavour.
                boolean inHistory = scoped.length == 1 && hasHeading(phrase, subject, previous, history);
                if (inQuestion) score = Math.max(score, 10 + subject.size());
                else if (inHistory) score = Math.max(score, subject.size());
            }
            if (score > bestScore) { best = entry.getKey(); bestScore = score; }
        }
        return best;
    }

    String guideText(String id) { return guides.get(id)[1]; }

    String guideText(String id, RecipeAnswer.Language language) {
        String[] fields = guides.get(id);
        if (fields == null) return null;
        if (!language.mandarin() || fields.length != 6) return fields[1];
        return fields[language == RecipeAnswer.Language.SIMPLIFIED ? 4 : 3];
    }

    boolean mentionsIngredient(String question) { return !mentionedIngredients(question).isEmpty(); }

    String ingredientSources(String question) {
        List<String> sources = new ArrayList<>();
        for (String id : mentionedIngredients(question)) {
            sources.add("[" + id + "] " + ingredients.get(id).source);
            if (sources.size() == 2) break;
        }
        return TextUtils.join("\n", sources);
    }

    JSONArray ingredientContext(String question, String priorQuestion) {
        Set<String> matches = mentionedIngredients(question);
        if (matches.isEmpty()) matches = mentionedIngredients(priorQuestion);
        Iterable<String> ids = matches;
        JSONArray projected = new JSONArray();
        int chars = 0;
        for (String id : ids) {
            String context = ingredients.get(id).context;
            if (chars + context.length() > 600 || RecipeAnswer.unsafeProse(context)) continue;
            projected.put(context);
            chars += context.length();
            if (projected.length() == 8) break;
        }
        return projected;
    }

    static String lower(String text) {
        return RecipeAnswer.normalized(text).toLowerCase(Locale.ROOT);
    }

    private static Set<String> words(String text) {
        Set<String> terms = new LinkedHashSet<>();
        String normalized = lower(text)
                .replaceAll("\\b(?:remove|take off) (?:the |its )?(?:cover|lid)\\b", "uncover")
                .replaceAll("\\b(?:lid|covered|covering)\\b", "cover")
                .replaceAll("\\b(?:chop\\w*|slic\\w*|dic(?:e|ed|ing)|cut(?:ting)?)\\b", "cut")
                .replaceAll("\\b(?:pat |blot )(?:\\p{L}+ ){0,5}dry\\b", "dry")
                .replaceAll("\\b(?:moisture|damp\\w*|wett?\\w*)\\b", "dry")
                .replaceAll("\\b(?:greas\\w*|brush\\w*|coat\\w*)\\b", "brush")
                .replaceAll("\\b(?:tin|pan)\\b", "pan")
                .replaceAll("\\b(?:thinly|thin|thick|thickly|thickness)\\b", "thickness");
        for (String word : normalized.split("[^\\p{L}]+")) {
            if (word.isEmpty() || COMMON.contains(word)) continue;
            if (word.endsWith("oes")) word = word.substring(0, word.length() - 2);
            else if (word.length() > 5 && word.endsWith("ing")) word = word.substring(0, word.length() - 3);
            else if (word.length() > 4 && word.endsWith("ed")) word = word.substring(0, word.length() - 2);
            else if (word.length() > 3 && word.endsWith("s")) word = word.substring(0, word.length() - 1);
            if (word.length() > 3 && word.endsWith("e")) word = word.substring(0, word.length() - 1);
            terms.add(word);
        }
        return terms;
    }

    static boolean related(String one, String other) {
        return !Collections.disjoint(words(one), words(other));
    }

    // Context for a general tip can mention an action without supplying its reason or an alternative.
    List<Passage> adviceContext(String question, Passage previous) {
        List<Passage> ranked = new ArrayList<>();
        Set<String> terms = words(question);
        Map<Passage, Integer> scores = new HashMap<>();
        for (Passage passage : ordered) {
            int score = passage == previous ? 3 : 0;
            for (String term : terms) if (passage.terms.contains(term))
                score += frequency.get(term) == 1 ? 4 : 2;
            if (score > 0 && passage.text.length() <= 400 && !RecipeAnswer.unsafeProse(passage.text)) {
                scores.put(passage, score);
                ranked.add(passage);
            }
        }
        ranked.sort((a, b) -> Integer.compare(scores.get(b), scores.get(a)));
        List<Passage> selected = new ArrayList<>(ranked.subList(0, Math.min(2, ranked.size())));
        selected.sort((a, b) -> Integer.compare(ordered.indexOf(a), ordered.indexOf(b)));
        return selected;
    }

    static boolean follows(String question) {
        return NEXT.matcher(lower(question)).find();
    }

    static boolean namedStep(String question) {
        return STEP.matcher(lower(question)).find();
    }

    static boolean asksTiming(String question) {
        String q = lower(question);
        return ASK_TIME.matcher(q).find() || ASK_HEAT.matcher(q).find() || EXACT_TIME.matcher(q).find();
    }

    static boolean unsupportedDetail(String question) {
        return GAP.matcher(question).find();
    }

    static boolean explains(Passage passage) {
        return EXPLANATION.matcher(passage.text).find();
    }

    static boolean needsReferent(String question) {
        String q = lower(question);
        return follows(q) || q.matches("^(?:what (?:about|do (?:i|we) use for)|how (?:much|many) of)"
                + " (?:it|this|that|them)\\b.*");
    }

    static boolean directInstruction(String question) {
        String q = SOURCE_LEAD.matcher(lower(question)).replaceFirst("");
        return !ALTERNATIVE.matcher(q).find() && !REASON.matcher(q).find() && (follows(q)
                || q.matches("^(?:how|when|where|which|what|show|read)\\b.*"));
    }

    static boolean asksAfterEvent(String question) {
        return AFTER_EVENT.matcher(SOURCE_LEAD.matcher(lower(question)).replaceFirst("")).matches();
    }

    static boolean overview(String question) {
        String q = lower(question);
        return q.matches(".*\\b(?:walk (?:me|us) through|summari[sz]e|overview|outline the (?:method|steps)|how (?:do i|to) (?:make|cook) (?:this|it))\\b.*");
    }

    Selection select(String question, Passage previous) {
        String q = SOURCE_LEAD.matcher(lower(question)).replaceFirst("");
        if (overview(q))
            return new Selection(ordered, false, false);
        if (previous != null && q.matches(".*\\b(?:look like|at that point|at that stage)\\b.*")
                && FINISH.matcher(previous.text).find())
            return new Selection(Collections.singletonList(previous), false, false);
        if (follows(q)) return after(previous);
        if (asksAfterEvent(q)) {
            String event = q.substring(q.indexOf(" after ") + 7);
            List<Passage> events = best(event, null);
            if (events.size() == 1) {
                Passage match = events.get(0);
                Matcher then = THEN.matcher(match.text);
                Set<String> terms = words(event);
                if (then.find() && !terms.isEmpty()
                        && words(match.text.substring(0, then.start())).containsAll(terms)) {
                    // The same sentence already contains the next action. Retain its
                    // original anchor and the rest of this source step for verification.
                    List<Passage> tail = new ArrayList<>();
                    for (int i = ordered.indexOf(match); i < ordered.size() && match.id.equals(ordered.get(i).id); i++)
                        tail.add(ordered.get(i));
                    return new Selection(tail, false, false);
                }
                return after(match);
            }
            return new Selection(Collections.emptyList(), events.size() > 1, events.isEmpty());
        }
        if (START.matcher(q).find() && !ordered.isEmpty() && words(q).stream().allMatch(
                word -> Arrays.asList("start", "begin", "first", "cook").contains(word)))
            return new Selection(Collections.singletonList(ordered.get(0)), false, false);
        Matcher explicit = STEP.matcher(q);
        if (explicit.find()) {
            Set<String> ids = new LinkedHashSet<>();
            do { ids.add(sourceStepId(explicit)); } while (explicit.find());
            List<Passage> step = new ArrayList<>();
            for (Passage passage : ordered)
                if (ids.contains(passage.id)
                        && (!EXACT_TIME.matcher(q).find() || STATED_TIME.matcher(passage.text).find())
                        && qualifies(passage, ASK_TIME.matcher(q).find(), ASK_HEAT.matcher(q).find(), false, false, false))
                    step.add(passage);
            boolean missing = ids.stream().anyMatch(id -> step.stream().noneMatch(p -> p.id.equals(id)));
            return new Selection(step, false, missing);
        }
        if (asksForStepText(q)) return new Selection(Collections.emptyList(), true, false);
        Set<Passage> picked = new LinkedHashSet<>();
        Passage earlier = null;
        boolean ambiguous = false, missing = false;
        for (String part : q.split("\\s+(?:and|also)\\s+(?=(?:how|when|what|which|where|why)\\b)|[?;]\\s*")) {
            if (part.isEmpty()) continue;
            if (GAP.matcher(part).find()) { missing = true; continue; }
            boolean timing = ASK_TIME.matcher(part).find();
            boolean sequence = earlier != null && timing && part.matches(".*\\bafter (?:it|this|that)\\b.*");
            if (sequence) {
                int index = ordered.indexOf(earlier);
                if (index > 0 && TIME.matcher(ordered.get(index - 1).text).find())
                    picked.add(ordered.get(index - 1));
                if (TIME.matcher(earlier.text).find()) picked.add(earlier);
                else if (index + 1 < ordered.size() && TIME.matcher(ordered.get(index + 1).text).find())
                    picked.add(ordered.get(index + 1));
                else missing = true;
                continue;
            }
            int before = part.indexOf(" before ");
            if (before >= 0 && part.substring(0, before)
                    .matches("^(?:how\\b.*\\bprep\\w*|what\\b.*\\b(?:do|happens?|comes?))\\b.*")) {
                List<Passage> events = best(part.substring(before + 8), null);
                int index = events.size() == 1 ? ordered.indexOf(events.get(0)) : -1;
                if (index > 0) {
                    Set<String> subjects = words(part.substring(0, before));
                    subjects.removeAll(Arrays.asList("happen", "com", "prep"));
                    int end = index - 1;
                    while (end >= 0 && !subjects.isEmpty()
                            && Collections.disjoint(subjects, ordered.get(end).terms)) end--;
                    if (end < 0) { missing = true; continue; }
                    Passage prior = ordered.get(end);
                    int first = end;
                    while (first > 0 && ordered.get(first - 1).id.equals(prior.id)) first--;
                    picked.addAll(ordered.subList(first, end + 1));
                    continue;
                }
            }
            List<Passage> matches = best(part, previous);
            if (matches.size() == 1) {
                Passage match = matches.get(0);
                int index = ordered.indexOf(match);
                if (part.startsWith("when ") && index > 0
                        && TIME.matcher(ordered.get(index - 1).text).find()
                        && (match.id.equals(ordered.get(index - 1).id)
                            || lower(match.text).matches(".*\\b(?:then|further|another|afterward)\\b.*")))
                    picked.add(ordered.get(index - 1));
                picked.add(match);
                earlier = match;
            } else {
                ambiguous |= matches.size() > 1;
                missing |= matches.isEmpty();
            }
        }
        List<Passage> readingOrder = new ArrayList<>(picked);
        readingOrder.sort((a, b) -> Integer.compare(ordered.indexOf(a), ordered.indexOf(b)));
        return new Selection(readingOrder, ambiguous, missing);
    }

    private Selection after(Passage previous) {
        int index = ordered.indexOf(previous);
        return index >= 0 && index + 1 < ordered.size()
                ? new Selection(Collections.singletonList(ordered.get(index + 1)), false, false)
                : new Selection(Collections.emptyList(), previous == null, previous != null);
    }

    private List<Passage> best(String query, Passage previous) {
        Set<String> terms = words(query);
        boolean timing = ASK_TIME.matcher(query).find();
        boolean temperature = ASK_HEAT.matcher(query).find();
        boolean exactTime = EXACT_TIME.matcher(query).find();
        boolean finish = query.matches(".*\\b(?:done|ready|doneness)\\b.*");
        boolean why = REASON.matcher(query).find();
        boolean substitute = ALTERNATIVE.matcher(query).find();
        Matcher outcome = OUTCOME.matcher(query);
        Set<String> required = new LinkedHashSet<>();
        while (outcome.find()) required.addAll(words(outcome.group()));
        Set<String> topics = new LinkedHashSet<>(terms);
        topics.removeAll(TIMING_WORDS);
        String lead = topics.isEmpty() ? "" : topics.iterator().next();
        String pair = topics.stream().limit(2).reduce((a, b) -> a + " " + b).orElse("");
        if (previous != null && (topics.isEmpty() || previous.terms.containsAll(topics))
                && (!exactTime || STATED_TIME.matcher(previous.text).find())
                && qualifies(previous, timing, temperature, finish, why, substitute))
            return Collections.singletonList(previous);
        if (topics.isEmpty() && !timing && !temperature && !exactTime && !finish) return Collections.emptyList();
        List<Passage> found = new ArrayList<>();
        int best = 0;
        for (Passage passage : ordered) {
            if (!passage.terms.containsAll(required)
                    || exactTime && !STATED_TIME.matcher(passage.text).find()
                    || !qualifies(passage, timing, temperature, finish, why, substitute)) continue;
            int score = 0;
            for (String term : topics) {
                if (!passage.terms.contains(term)) continue;
                score += (frequency.get(term) == 1 ? 4 : 2) + (term.equals(lead) ? 2 : 0);
            }
            if (score == 0 && !topics.isEmpty()) continue;
            // Don't let a shared ingredient outweigh the requested action or property.
            if (topics.size() > 1 && !passage.terms.contains(lead) && score < 6) continue;
            if (pair.indexOf(' ') != -1 && TextUtils.join(" ", passage.terms).contains(pair)) score += 2;
            if (score + 1 > best) {
                best = score + 1;
                found.clear();
            }
            if (score + 1 == best) found.add(passage);
        }
        return found;
    }

    private static boolean qualifies(Passage passage, boolean timing, boolean temperature,
                                     boolean finish, boolean why, boolean substitute) {
        return (!timing || TIME.matcher(passage.text).find())
                && (!temperature || TEMPERATURE.matcher(passage.text).find())
                && (!finish || FINISH.matcher(passage.text).find())
                && (!why || explains(passage))
                && (!substitute || ALTERNATIVE.matcher(passage.text).find());
    }

    private static List<Passage> bounded(List<Passage> passages) {
        List<Passage> result = new ArrayList<>();
        int chars = 0;
        for (Passage passage : passages) {
            chars += passage.text.length();
            if (result.size() == 4 || chars > 1000) break;
            result.add(passage);
        }
        return result;
    }

    static JSONObject json(List<Passage> passages) throws JSONException {
        JSONObject result = new JSONObject();
        for (Passage passage : passages) {
            String text = result.optString(passage.id);
            result.put(passage.id, text.isEmpty() ? passage.text : text + " " + passage.text);
        }
        return result;
    }
}
