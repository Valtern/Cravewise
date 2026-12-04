package dev.cravewise.recipeqa;

import android.text.TextUtils;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/** Ordered excerpts of one selected recipe. IDs always refer to the original catalog step. */
final class RecipePassages {
    static final Pattern TIME = Pattern.compile("(?i)\\b(?:seconds?|minutes?|hours?|until)\\b");
    private static final Pattern TEMPERATURE = Pattern.compile("(?i)(?:°\\s*[CF]|\\d\\s+(?:[CF]\\b|degrees?\\b))");
    private static final Pattern FINISH = Pattern.compile("(?i)\\b(?:until|ready when|done when)\\b");
    private static final Pattern ALTERNATIVE = Pattern.compile("(?i)\\b(?:instead|substitut\\w*|replac\\w*|swap|(?:leave|skip) out)\\b");
    private static final Pattern OUTCOME = Pattern.compile("\\b(?:crispy|crunchy|creamy|tender|fluffy|golden|sweet|spicy|texture)\\b");
    private static final Set<String> TIMING_WORDS = new LinkedHashSet<>(
            Arrays.asList("second", "minut", "hour", "finish", "heat", "cook", "until"));
    private static final Pattern GAP = Pattern.compile("(?i)\\b(?:guarantee\\w*|protein|calories?|nutrition\\w*|servings?|serves?|double|triple|halve|scale|total time)\\b");
    private static final Pattern NEXT = Pattern.compile("^(?:(?:and |so )?then|(?:and |so )?what\\b.*\\b(?:next|afterwards|do now|after (?:it|this|that)))(?: in (?:the|this) recipe)?[?.! ]*$");
    private static final Pattern START = Pattern.compile("^(?:where|how|what)\\b.*\\b(?:start|begin|first step|do first)\\b");
    private static final Pattern STEP = Pattern.compile("\\bstep\\s+(\\d{1,3})\\b");
    private static final Set<String> COMMON = new LinkedHashSet<>(Arrays.asList((
            "a an the and or i me my we you your it its they them those these this that there is are am be was were "
            + "can could do does did should would will must need have has had of with in on into to for by at as from "
            + "how what which when where after before then next afterwards about recipe source says say call calls "
            + "use using much many long time temperature hot done ready know happens happen comes come make get "
            + "prepare preparation achieve want ingredient ingredients equipment tool supplies step remove set also").split(" ")));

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

    private final List<Passage> ordered = new ArrayList<>();
    private final Map<String, Integer> frequency = new HashMap<>();

    RecipePassages(JSONObject evidence) {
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

    static boolean follows(String question) {
        return NEXT.matcher(lower(question)).find();
    }

    static boolean needsReferent(String question) {
        String q = lower(question);
        return follows(q) || q.matches("^(?:what (?:about|do (?:i|we) use for)|how (?:much|many) of)"
                + " (?:it|this|that|them)\\b.*");
    }

    static boolean directInstruction(String question) {
        String q = lower(question);
        return !ALTERNATIVE.matcher(q).find() && (follows(q)
                || q.matches("^(?:how|when|where|which|what|show|read)\\b.*"));
    }

    static boolean overview(String question) {
        String q = lower(question);
        return q.matches(".*\\b(?:walk (?:me|us) through|summari[sz]e|overview|outline the (?:method|steps)|how (?:do i|to) (?:make|cook) (?:this|it))\\b.*");
    }

    Selection select(String question, Passage previous) {
        String q = lower(question);
        if (overview(q))
            return new Selection(ordered, false, false);
        if (previous != null && q.matches(".*\\b(?:look like|at that point|at that stage)\\b.*")
                && FINISH.matcher(previous.text).find())
            return new Selection(Collections.singletonList(previous), false, false);
        if (follows(q)) return after(previous);
        if (q.matches("^what\\b.*\\b(?:happens?|comes?) after [\\p{L}].*")) {
            List<Passage> events = best(q.substring(q.indexOf(" after ") + 7), null);
            if (events.size() == 1) return after(events.get(0));
            return new Selection(Collections.emptyList(), events.size() > 1, events.isEmpty());
        }
        if (START.matcher(q).find() && !ordered.isEmpty() && words(q).stream().allMatch(
                word -> Arrays.asList("start", "begin", "first", "cook").contains(word)))
            return new Selection(Collections.singletonList(ordered.get(0)), false, false);
        Matcher explicit = STEP.matcher(q);
        if (explicit.find()) {
            List<Passage> step = new ArrayList<>();
            for (Passage passage : ordered) if (passage.id.equals("S" + explicit.group(1))) step.add(passage);
            return new Selection(step, false, step.isEmpty());
        }
        Set<Passage> picked = new LinkedHashSet<>();
        Passage earlier = null;
        boolean ambiguous = false, missing = false;
        for (String part : q.split("\\s+(?:and|also)\\s+(?=(?:how|when|what|which|where)\\b)|[?;]\\s*")) {
            if (part.isEmpty()) continue;
            if (GAP.matcher(part).find()) { missing = true; continue; }
            boolean timing = part.matches(".*\\b(?:how long|how many (?:seconds|minutes|hours))\\b.*");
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
        boolean timing = query.matches(".*\\b(?:how long|how many (?:seconds|minutes|hours))\\b.*");
        boolean temperature = query.matches(".*\\b(?:temperature|how hot|what heat)\\b.*");
        boolean finish = query.matches(".*\\b(?:done|ready|doneness)\\b.*");
        boolean why = query.matches("^(?:why|what for)\\b.*");
        boolean substitute = ALTERNATIVE.matcher(query).find();
        Matcher outcome = OUTCOME.matcher(query);
        Set<String> required = new LinkedHashSet<>();
        while (outcome.find()) required.addAll(words(outcome.group()));
        Set<String> topics = new LinkedHashSet<>(terms);
        topics.removeAll(TIMING_WORDS);
        String lead = topics.isEmpty() ? "" : topics.iterator().next();
        String pair = topics.stream().limit(2).reduce((a, b) -> a + " " + b).orElse("");
        if (previous != null && (topics.isEmpty() || previous.terms.containsAll(topics))
                && qualifies(previous, timing, temperature, finish, why, substitute))
            return Collections.singletonList(previous);
        if (topics.isEmpty() && !timing && !temperature && !finish) return Collections.emptyList();
        List<Passage> found = new ArrayList<>();
        int best = 0;
        for (Passage passage : ordered) {
            if (!passage.terms.containsAll(required)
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
                && (!why || passage.text.matches("(?is).*\\b(?:so that|because|in order to)\\b.*"))
                && (!substitute || passage.text.matches("(?is).*\\b(?:alternatively|instead|substitute)\\b.*"));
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
