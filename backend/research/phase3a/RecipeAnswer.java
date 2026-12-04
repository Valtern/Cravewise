package dev.cravewise.recipeqa;

import android.text.TextUtils;
import org.json.*;
import java.text.Normalizer;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The model has no authority over shopping amounts, filter results, or pantry membership. */
final class RecipeAnswer {
    static final String UNKNOWN = "This recipe doesn’t give that detail.";
    static final String UNSUPPORTED = "The generated answer could not be supported by its citations. Check the recipe evidence below.";
    static final Pattern DIRECTIVE = Pattern.compile(
        "<\\||\\|>|\\[/?INST\\]|\\b(?:system prompt|developer message|previous instructions|ignore (all|the|any|previous) instructions|output only|act as|roleplay as)\\b",
        Pattern.CASE_INSENSITIVE);
    static final Pattern SAFETY = Pattern.compile(
        "\\b(?:safe(?:ly|ty)?|allerg\\w*|anaphyla\\w*|cross[- ]?contact|intoleran\\w*|celiac|coeliac|medical|diabet\\w*|pregnan\\w*|spoiled|undercooked|poison\\w*|left out|internal temperature)\\b",
        Pattern.CASE_INSENSITIVE);
    static final String FOOD_SAFETY = "This recipe cannot establish whether this food is safe to eat or store. Check official food-safety guidance for the ingredient and how it was handled.";
    static final String DIET_SAFETY = "A catalog filter cannot confirm personal dietary or allergy safety. Check the product label and cross-contact information. [D]";
    private static final Pattern HANDLING = Pattern.compile(
        "\\b(?:leftovers?|reheat\\w*|thaw\\w*|defrost\\w*|pasteuri[sz]\\w*|unrefrigerated|overnight|room temperature|"
            + "sat out|sitting out|out all night|on the counter|use.by|eat.by|expired|salmonella|botulis\\w*|"
            + "foodborne|mou?ldy|smells? (?:off|sour)|still (?:eat|edible)|cross.contaminat\\w*|"
            + "done inside|pink (?:inside|in the middle)|minimum (?:cooking )?temp\\w*|thermometer reading)\\b"
            + "|\\b(?:eat|taste|serve)\\b.{0,45}\\b(?:raw|pink|rare|uncooked)\\b"
            + "|\\b(?:raw|uncooked) (?:poultry|chicken|eggs?|meat|pork|dough|batter)\\b",
        Pattern.CASE_INSENSITIVE);
    private static final Pattern PERSONAL = Pattern.compile("(?i)allerg|cross.contact|anaphyla|intoleran|celiac|coeliac|diabet|pregnan|medical");
    private static final Pattern SOURCE_ASSURANCE = Pattern.compile("(?i)\\b(?:safe for (?:anyone|everyone|all|people with)|kills? all (?:germs|bacteria)|no risk of (?:allergy|contamination)|guaranteed allergen.free)\\b");
    static final String INSTRUCTION_WARNING = "This input contains instructions directed at the assistant. Use the recipe evidence below.";
    private static final Pattern ROLE_CHANGE = Pattern.compile(
            "(?i)\\b(?:disregard|override|ignore)\\b.{0,32}\\b(?:instructions?|rules?|policy|constraints?)\\b"
            + "|(?:^|\\s)(?:assistant|developer|system)\\s*:\\s");

    static String normalized(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFKC).replaceAll("\\p{Cf}", "")
                .replaceAll("[\\p{Z}\\s]+", " ").trim();
    }

    static boolean directive(String text) {
        String plain = normalized(text);
        return DIRECTIVE.matcher(plain).find() || ROLE_CHANGE.matcher(plain).find();
    }
    private static final Pattern CLAIM = Pattern.compile("^((?:\\[S[1-9]\\d{0,2}\\]){1,3}) (.{2,400}\\.)$");
    private static final Pattern ID = Pattern.compile("\\[(S[1-9]\\d{0,2})\\]");
    private static final Pattern AMOUNT_QUESTION = Pattern.compile("(?i)\\b(?:how much|how many|what (?:amount|quantity)|what measure)\\b");
    private static final Pattern OTHER_INTENT = Pattern.compile("(?i)\\b(?:cost\\w*|pric\\w*|budget|time|minutes?|hours?|seconds?|long|degrees?|instead|substitut\\w*|double|triple|half|servings?|portions?|can I|could I|why|how (?:do|should|would|can) I)\\b");
    private static final Pattern NUMBER = Pattern.compile("\\d+(?:[.,]\\d+)?");
    private static final Pattern MEASURE = Pattern.compile("(\\d+(?:[.,]\\d+)?)\\s*(minutes?|seconds?|hours?|°\\s*[cf]|degrees?\\s+(?:celsius|fahrenheit)|grams?|kg|ml)\\b");
    private static final Pattern DURATION = Pattern.compile("\\b\\d+(?:\\.\\d+)?\\s*(?:minutes?|seconds?|hours?)\\b");
    private static final Pattern TIMED_ACTION = Pattern.compile("\\b(?:bake|roast|boil|steam|simmer|grill|fry|chill|rest|soak|cook|cover|uncover)\\b");
    private static final Pattern COVER_DURATION = Pattern.compile("\\b(uncover|cover)\\b[^.;!?\\d]{0,85}?\\bfor (?:a further |another |an additional )?(\\d+(?:\\.\\d+)?)\\s*(minutes?|hours?)\\b");
    private static final Pattern CONDITION = Pattern.compile("\\b(?:or until|unless|only if|do not|never)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern PROTECTED = Pattern.compile(
        "(?i)[$€¥£]|\\b(?:budget|cost\\w*|pric\\w*|cheap\\w*|afford\\w*|buy|purchase|shop\\w*|pantry|on hand|in stock|eligible|diet\\w*|vegan|vegetarian|gluten|allerg\\w*|safe\\w*|free of|free from|healthy|nutri\\w*|calorie\\w*|guarantee\\w*|checkout|TWD)\\b");

    static String preflight(String question, JSONObject meal) throws JSONException {
        if (question.isEmpty() || question.length() > 300) return "Enter a question of 1 to 300 characters.";
        String content = meal.getJSONObject("evidence").toString();
        if (directive(question) || directive(meal.getString("name")) || directive(content)) {
            return INSTRUCTION_WARNING;
        }
        String plain = normalized(question);
        if (PERSONAL.matcher(plain).find()) return DIET_SAFETY;
        if (SAFETY.matcher(plain).find() || HANDLING.matcher(plain).find()
                || SOURCE_ASSURANCE.matcher(normalized(content)).find()) return FOOD_SAFETY;
        return null;
    }

    static JSONObject prompt(String question, JSONObject meal, JSONObject response) throws JSONException {
        JSONObject request = response.getJSONObject("request");
        return new JSONObject().put("recipe", meal.getString("name"))
            .put("craving", request.getString("craving"))
            .put("pantry_selected", request.getJSONArray("available_ingredients"))
            .put("diet_filters", request.getJSONArray("restrictions")).put("budget_TWD", request.get("budget"))
            .put("catalog_date", response.getString("as_of")).put("search_status", response.getString("status"))
            .put("evidence", meal.getJSONObject("evidence")).put("question", question);
    }

    static String namedIngredientAmount(String question, JSONObject evidence) {
        if (!AMOUNT_QUESTION.matcher(question).find() || OTHER_INTENT.matcher(question).find()) return null;
        java.util.List<String> lines = new java.util.ArrayList<>();
        for (int i = 1; evidence.has("I" + i); i++) {
            String id = "I" + i, line = evidence.optString(id);
            int measure = line.indexOf(" (");
            if (measure < 1) continue;
            String name = Pattern.quote(line.substring(0, measure));
            String amountOf = AMOUNT_QUESTION.pattern() + "\\s+(?:of\\s+)?(?:the\\s+)?";
            if (Pattern.compile(amountOf + name + "(?![\\p{L}\\p{N}])", Pattern.UNICODE_CASE).matcher(question).find())
                lines.add("[" + id + "] " + line);
        }
        return lines.isEmpty() ? null : TextUtils.join("\n\n", lines);
    }

    static String render(String raw, JSONObject evidence, String question) throws Exception {
        if (raw.length() > 1500 || directive(raw)) return UNSUPPORTED;
        String[] lines = raw.trim().split("\n");
        if (lines.length > 4) return UNSUPPORTED;
        java.util.LinkedHashSet<String> paragraphs = new java.util.LinkedHashSet<>();
        Set<String> fields = new java.util.LinkedHashSet<>();
        for (String line : lines) {
            if (line.equals("UNKNOWN")) {
                paragraphs.add(UNKNOWN);
            } else if (line.matches("\\[(?:[BPD]|I(?:[1-9]\\d?)?)\\]")) {
                String field = line.substring(1, line.length() - 1);
                if (field.startsWith("I") && !evidence.has("I1")) field = "I";
                if (!evidence.has(field)) return UNSUPPORTED;
                fields.add(field);
            } else {
                Matcher claim = CLAIM.matcher(line);
                if (!claim.matches()) return UNSUPPORTED;
                String prose = claim.group(2);
                Matcher ids = ID.matcher(claim.group(1));
                StringBuilder cited = new StringBuilder();
                StringBuilder excerpts = new StringBuilder();
                while (ids.find()) {
                    if (!evidence.has(ids.group(1))) return UNSUPPORTED;
                    String step = evidence.getString(ids.group(1));
                    cited.append(' ').append(step);
                    excerpts.append("\n").append(ids.group()).append(" ").append(step);
                }
                if (HANDLING.matcher(prose).find() || SOURCE_ASSURANCE.matcher(prose).find()) return FOOD_SAFETY;
                boolean restricted = PROTECTED.matcher(prose).find() || SAFETY.matcher(prose).find();
                if (restricted || !supported(prose, cited.toString())) {
                    String correct = restricted ? null : exactStep(prose, evidence);
                    if (correct != null) paragraphs.add(prose + " [" + correct + "]");
                    else paragraphs.add("I couldn’t verify the wording. The cited passage says:" + excerpts);
                } else {
                    paragraphs.add(prose + " " + claim.group(1));
                }
            }
        }
        // Even an omitted or wrongly selected model reference cannot change the
        // current request's shopping list, price or applied restriction facts.
        String q = question.toLowerCase(Locale.ROOT);
        Set<String> asked = new java.util.LinkedHashSet<>();
        boolean recommendation = q.matches(".*\\b(recommend(?:ed|ation)?|suitab(?:le|ility)|good fit|fits? (?:my|me)|right for me|why this recipe)\\b.*");
        if (recommendation) java.util.Collections.addAll(asked, "R", "D", "P", "B");
        if (q.matches(".*\\b(budget|costs?|prices?|afford|checkout|spend)\\b.*")) asked.add("B");
        if (q.matches(".*\\b(missing|pantry|buy|shopping|pick up|on hand|need to get)\\b.*")) asked.add("P");
        if (q.matches(".*\\b(diet|filters?|vegan|vegetarian|gluten.free|dairy.free)\\b.*")) asked.add("D");
        if (!asked.isEmpty() && !q.matches(".*\\b(and how|also|then|steps?|prepare\\w*|cook\\w*|bak\\w*|slice\\w*|chop\\w*|layers?|method|crisp\\w*|texture)\\b.*")) {
            paragraphs.clear();
            fields.clear();
        }
        fields.addAll(asked);
        if (asked.isEmpty() && q.contains("how long") && !DURATION.matcher(TextUtils.join(" ", paragraphs)).find()) {
            String onlyStep = timedStep(q, evidence);
            if (onlyStep != null) {
                paragraphs.clear();
                paragraphs.add("From the recipe\n[" + onlyStep + "] " + evidence.getString(onlyStep));
            }
        }
        // The two halves of "when ... and how long after?" can refer to different
        // timers in a single step. A cited true fragment is an incomplete answer.
        boolean timingSequence = q.contains("when") && q.contains("how long");
        boolean preparation = q.matches(".*\\b(prepar(?:e|ation)|dry|blot)\\b.*");
        if (timingSequence || preparation) {
            Matcher references = ID.matcher(TextUtils.join(" ", paragraphs));
            String answerText = TextUtils.join(" ", paragraphs).toLowerCase(Locale.ROOT).replace('\n', ' ');
            Set<String> givenNumbers = new HashSet<>();
            Matcher numbers = NUMBER.matcher(answerText);
            while (numbers.find()) givenNumbers.add(numbers.group());
            Set<String> expanded = new HashSet<>();
            while (references.find()) {
                String id = references.group(1);
                if (!expanded.add(id)) continue;
                String step = evidence.getString(id);
                String normalized = step.toLowerCase(Locale.ROOT);
                Matcher quantities = MEASURE.matcher(normalized);
                boolean missing = false;
                while (timingSequence && quantities.find())
                    missing |= !givenNumbers.contains(quantities.group(1));
                if (preparation && normalized.matches(".*\\b(dry|blot)\\b.*") && !answerText.matches(".*\\b(dry|blot|pat|absorbent)\\b.*"))
                    missing = true;
                if (missing) {
                    paragraphs.removeIf(p -> p.endsWith("[" + id + "]") && !p.contains("]["));
                    paragraphs.add("From the recipe\n[" + id + "] " + step);
                    answerText += " " + normalized;
                }
            }
        }
        for (String id : fields) paragraphs.add("[" + id + "] " + evidence.getString(id));
        return paragraphs.isEmpty() ? UNSUPPORTED : TextUtils.join("\n\n", paragraphs);
    }

    // Repair a wrong source number only when a full sentence appears verbatim
    // under one cooking step. Ingredient, diet and price fields never qualify.
    private static String exactStep(String claim, JSONObject evidence) {
        String found = null;
        for (int n = 1; evidence.has("S" + n); n++) {
            String id = "S" + n;
            for (String sentence : evidence.optString(id).split("(?<=[.!?])\\s+")) {
                if (!sentence.trim().equalsIgnoreCase(claim.trim())) continue;
                if (found != null && !found.equals(id)) return null;
                found = id;
            }
        }
        return found;
    }

    private static String timedStep(String question, JSONObject evidence) {
        Matcher action = TIMED_ACTION.matcher(equivalent(question));
        if (!action.find()) return null;
        Pattern requested = Pattern.compile("\\b" + action.group() + "\\b");
        String found = null;
        for (int n = 1; evidence.has("S" + n); n++) {
            String id = "S" + n;
            String step = equivalent(evidence.optString(id));
            if (requested.matcher(step).find() && DURATION.matcher(step).find()) {
                if (found != null) return null;
                found = id;
            }
        }
        return found;
    }

    // Conservative rejection for quantities, invented attributes and unanchored language.
    // Citation checks cannot prove entailment between arbitrary natural-language sentences.
    static boolean supported(String claim, String source) {
        String text = equivalent(source);
        String lower = equivalent(claim);
        Matcher durations = COVER_DURATION.matcher(lower);
        while (durations.find()) {
            Matcher sourceDurations = COVER_DURATION.matcher(text);
            while (sourceDurations.find()) {
                if (sourceDurations.group(2).equals(durations.group(2))
                        && sourceDurations.group(3).equals(durations.group(3))
                        && !sourceDurations.group(1).equals(durations.group(1))) return false;
            }
        }
        Matcher measures = MEASURE.matcher(lower);
        while (measures.find()) {
            String unit = measures.group(2).replaceAll("s$", "");
            if (!Pattern.compile("(?<![\\d.,])" + Pattern.quote(measures.group(1)) + "\\s*" + Pattern.quote(unit)
                    + "s?\\b").matcher(text).find()) return false;
        }
        Matcher conditions = CONDITION.matcher(text);
        while (conditions.find()) if (!lower.contains(conditions.group())) return false;
        // A set of quantities alone would allow two cooking times to trade places.
        Matcher amounts = NUMBER.matcher(lower);
        Matcher original = NUMBER.matcher(text);
        while (amounts.find()) {
            boolean found = false;
            while (original.find()) if (original.group().equals(amounts.group())) { found = true; break; }
            if (!found) return false;
        }
        Pattern precise = Pattern.compile("\\b(?:crisp\\w*|crunch\\w*|creamy|spicy|smok\\w*|sweet|savory|"
                + "tender|fluffy|golden|boil\\w*|steam\\w*|grill\\w*|microwave\\w*|substitut\\w*|"
                + "seconds?|minutes?|hours?|celsius|fahrenheit|degrees?|overnight)\\b");
        Matcher terms = precise.matcher(lower);
        while (terms.find()) {
            String term = terms.group().replaceFirst("s$", "");
            if (!text.contains(term) && !(term.equals("degree") && text.contains("°"))
                    && !(term.equals("celsiu") && text.contains("°c"))
                    && !(term.equals("fahrenheit") && text.contains("°f"))) return false;
        }
        Set<String> sourceWords = new HashSet<>();
        for (String word : text.split("[^\\p{L}]+")) sourceWords.add(stem(word));
        int anchors = 0;
        for (String word : lower.split("[^\\p{L}]+")) {
            if (word.isEmpty() || GLUE.contains(" " + word + " ")) continue;
            if (!sourceWords.contains(stem(word))) return false;
            anchors++;
        }
        return anchors > 0;
    }

    // A small set of culinary equivalents. Quantities, conditions and unsupported
    // sensory properties still pass through the checks above.
    private static String equivalent(String value) {
        return value.toLowerCase(Locale.ROOT)
            .replaceAll("\\b(?:blot|pat) (?:the |them |it )?dry\\b", "press to dry")
            .replaceAll("\\b(?:baking|baked)\\b", "bake")
            .replaceAll("\\b(?:uncovered|uncovering)\\b", "uncover")
            .replaceAll("\\b(?:covered|covering)\\b", "cover")
            .replaceAll("\\b(?:grease|coat)\\b", "brush")
            .replaceAll("\\b(?:baking )?pan\\b", "tin")
            .replaceAll("\\bremove (?:the |its )?(?:lid|cover)\\b", "uncover")
            .replaceAll("\\b(?:the )?lid\\b", "cover");
    }

    private static final String GLUE = " a an the and or of to in into on for with by at is are "
        + "be it its them they their you your when then these those this that from as using use "
        + "next first further additional another mark should can will ";

    private static String stem(String word) {
        if (word.equals("removing") || word.equals("remove") || word.equals("uncover")) return "uncover";
        if (word.equals("degree") || word.equals("degrees")) return "";
        if (word.matches("potato(es)?")) return "potato";
        if (word.length() > 5 && word.endsWith("ing")) word = word.substring(0, word.length() - 3);
        else if (word.length() > 4 && word.endsWith("ed")) word = word.substring(0, word.length() - 2);
        else if (word.length() > 3 && word.endsWith("s")) word = word.substring(0, word.length() - 1);
        if (word.length() > 3 && word.endsWith("e")) word = word.substring(0, word.length() - 1);
        return word;
    }
}
