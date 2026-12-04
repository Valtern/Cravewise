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
            + "separate question|unrelated(?: question)?|moving on(?: to)?|let['’]s talk about)\\b[,:.!? ]*"
            + "|^(?:[換换](?:[個个]|一[個个])?[話话][題题]|[另新]一?[個个][問问][題题]|另外[問问]|[換换]一?[個个][問问][題题])[,，:：。!? ]*");
    private static final Pattern SAFETY_FOLLOW = Pattern.compile(
            "(?i)^(?:(?:so|but|then|and)[, ]+)*(?:why(?: not)?[?.! ]*$|"
            + "(?:(?:how long|what temperature)(?: (?:would|will|does) (?:it|that) (?:take|need))?)[?.! ]*$|"
            + "is (?:it|that) (?:still |then )?(?:fine|okay|ok|edible)\\b|"
            + "(?:what if|even if) (?:it|they) (?:still )?(?:smells?|looks?)\\b|"
            + "(?:what (?:about|if)|even if|how about|(?:can|could|should|would) i|how long (?:do|should|would) i)\\b[^?.!]*?"
            + "\\b(?:eat|serve|keep|heat|cool|cook|boil|use|drink|taste) (?:it|them|that|those|this)"
            + "(?=[?.!, ]*$|[, ]+(?:again|longer|more|less|further|until|even|if|with|at|for|now|cold|hot)\\b))"
            + "|^(?:那|所以|可是|如果|那如果)?[,， ]*(?:[為为]什[麼么]|多久|[幾几]度|怎[麼么][辦办]|"
            + "(?:它|[這这][樣样個个]|那[樣样個个])?(?:[還还]|能|可|要不要|行不行).{0,15}(?:吃|喝|煮|[熱热]|放|用|行|可以)|"
            + "(?:看起[來来]|[聞闻]起[來来]).{0,15}(?:正常|[沒没][問題问题]{2}|如何))");
    // This changes presentation and context, never whether an ordinary message can get an answer.
    private static final Pattern SMALL_TALK = Pattern.compile("(?i)^(?:(?:hi|hey|hello|thanks?|thank you|bye|good (?:morning|evening|night))\\b|(?:you(?:['’]re| are)|that (?:was|did)|this (?:was|is)) .{0,25}(?:helpful|useless|help|answer|frustrat)|(?:who are you|how are you|let['’]s cook|can we cook together)\\b)");
    private static final Pattern REFERS_BACK = Pattern.compile("(?i)\\b(?:it|them|that|those|this swap|the swap|the (?:taste|texture|flavou?r|difference)|what would change)\\b");
    private static final Pattern ZH_FOLLOW = Pattern.compile(
        "^(?:那|所以|然[後后]|接著|接着)|[這这][樣样]|那[樣样]|它|剛[才剛]|刚[才刚]|"
        + "(?:口感|味道|[為为]什[麼么]|多少|用量)(?:呢|[?？]|$)");
    private static final Pattern ZH_TALK = Pattern.compile(
        "^(?:你好|您好|嗨|哈[囉啰]|早安|晚安|[謝谢][謝谢]|感[謝谢]|再[見见]|你是[誰谁]|你好[嗎吗])");
    private static final Pattern ZH_CHANGE = Pattern.compile(
        "如果|假[設设]|改用|改成|[換换]成|替[代換换]|不[加放用]|[減减]半|加倍|"
        + "[換换]掉|改[變变]|[沒没]有.{1,16}(?:怎[麼么]|可以)|[兩两]倍");
    private static final Pattern ZH_OVERVIEW = Pattern.compile(
        "做法|步[驟骤]|(?:[這这]道|[這这][個个]菜|食[譜谱]).{0,10}(?:如何做|怎[麼么]做)|"
        + "^(?:怎[麼么]做|如何做)[?？ ]*$");
    private static final Pattern ZH_STEP = Pattern.compile(
        "第\\s*([1-9][0-9]{0,2}|[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九])\\s*步");
    private static final Pattern ZH_NEXT = Pattern.compile("下一步|接下[來来](?:呢|要|怎[麼么]|做|[?？]|$)|然[後后]呢");
    private static final Pattern ZH_TIME = Pattern.compile(
        "多久|多[長长][時間时间]{2}|[幾几]分[鐘钟]?|[幾几]小[時时]|(?:烤|煮|蒸|[燉炖燜焖炸])[時時]間|(?:烤|煮|蒸|[燉炖燜焖炸])时间");
    private static final Pattern ZH_TEMP = Pattern.compile(
        "[幾几]度|多少度|[溫温]度|火候|用[什甚][麼么]火");
    private static final Pattern SOURCE_TIME = Pattern.compile(
        "(?i)\\b(?:seconds?|minutes?|hours?|secs?|mins?|hrs?)\\b|分[鐘钟]|小[時时]|秒");
    private static final Pattern SOURCE_TEMP = Pattern.compile(
        "(?i)°|\\b(?:celsius|fahrenheit|degrees?|(?:low|medium|high) heat)\\b|[攝摄華华]氏|[大小中弱文][火]");
    private static final String ZH_UNITS = "(?:克|公斤|斤|毫升|公升|杯|大匙|小匙|湯匙|汤匙|勺|[顆颗個个片瓣滴份])";
    private static final Pattern ZH_QUANTITY = Pattern.compile(
        "^(?:.*?)(?:多少" + ZH_UNITS + "?|[幾几]" + ZH_UNITS + ")\\s*(.+)$"
        + "|^(.+?)(?:要|需要|應該|应该|得)?(?:放|用|加)?(?:多少" + ZH_UNITS + "?|[幾几]" + ZH_UNITS
        + "|的?(?:用量|份量|分量)(?:是多少|怎[麼么]算)?)$");
    private static final Pattern ZH_SOURCE = Pattern.compile(
        "原(?:食[譜谱]|做法)|[食菜][譜谱](?:[裡里中說说寫写上]|有|的)|照[食菜][譜谱]|"
        + "第.{1,4}步|哪一步|哪[個个]步[驟骤]");
    private static final String[][] ZH_ACTIONS = {
        {"[預预][熱热]", "\\bpreheat\\w*\\b"}, {"烤|焗", "\\b(?:bak|roast)\\w*\\b"},
        {"蒸", "\\bsteam\\w*\\b"}, {"炒", "\\b(?:fry|sauté|saute)\\w*\\b"},
        {"煮|[燉炖燜焖]", "\\b(?:boil|cook|simmer|stew|braise)\\w*\\b"},
        {"[靜静]置|休息", "\\b(?:rest|stand)\\b"}, {"浸泡|泡", "\\bsoak\\w*\\b"},
        {"切", "\\b(?:cut|chop|slice|dice)\\w*\\b"}, {"放入|加入", "\\b(?:add|fold in|stir in)\\b"}
    };
    private static final String[][] ZH_INGREDIENTS = {
        {"[鹽盐]|食[鹽盐]", "salt"}, {"海[鹽盐]", "sea salt"}, {"糖|砂糖|白糖", "sugar"},
        {"紅糖|红糖", "brown sugar"}, {"[雞鸡]蛋|蛋", "egg"}, {"麵粉|面粉", "flour"},
        {"橄[欖榄]油", "olive oil"}, {"油|食用油", "oil"}, {"奶油|黃油|黄油", "butter"},
        {"牛奶", "milk"}, {"[醬酱]油", "soy sauce"}, {"水", "water"}, {"豆腐", "tofu"},
        {"[蔥葱]", "scallion"}, {"洋[蔥葱]", "onion"}, {"大蒜|蒜", "garlic"}, {"薑|姜", "ginger"},
        {"核桃|胡桃", "walnut"}, {"榛[果子]", "hazelnut"}, {"白味噌|白味增", "white miso"},
        {"[紅红]味噌|[紅红]味增", "red miso"}, {"味噌|味增", "miso"},
        {"茄子", "aubergine"}, {"[馬马][鈴铃]薯|土豆", "potato"}, {"梨|梨子", "pear"},
        {"扁豆|小扁豆", "lentil"}
    };
    private static final Pattern QUOTED_STEP = Pattern.compile("^\\[(S[1-9]\\d{0,2})\\] ");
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

    private static final Pattern FOOD_STORAGE = Pattern.compile(
            "(?i)left out|sat out|sitting out|room temperature|overnight|unrefrigerated|on the counter|"
            + "out all night|room temp|[常室][溫温]|隔夜|[過过]夜|放.{0,8}(?:一晚|一夜)");
    private boolean storageContext;

    private String safetyReply(String warning, RecipeAnswer.Language language, boolean storageQuestion) {
        String message = RecipeAnswer.localized(warning, language);
        if (!storageQuestion || !RecipeAnswer.FOOD_SAFETY.equals(warning)) return message;
        String storage = passages.guideText("G7", language);
        return storage == null ? message : message + "\n\n" + cited("G7", storage);
    }

    synchronized String preflight(String question) throws JSONException {
        RecipeAnswer.Language language = RecipeAnswer.language(question);
        if (RecipeAnswer.directive(prefix.toString()))
            return RecipeAnswer.localized(RecipeAnswer.INSTRUCTION_WARNING, language);
        String reply = RecipeAnswer.preflight(question, meal);
        String plain = RecipeAnswer.normalized(question);
        if (reply == null && safetyContext != null && !TOPIC_CHANGE.matcher(plain).find()
                && SAFETY_FOLLOW.matcher(plain).find())
            return safetyReply(safetyContext, language, storageContext);
        return RecipeAnswer.localized(RecipeAnswer.FOOD_SAFETY, language).equals(reply)
                ? safetyReply(RecipeAnswer.FOOD_SAFETY, language, FOOD_STORAGE.matcher(plain).find()) : reply;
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
        RecipeAnswer.Language language = RecipeAnswer.language(q);
        for (String warning : new String[]{RecipeAnswer.FOOD_SAFETY, RecipeAnswer.DIET_SAFETY}) {
            boolean storage = shown.contains("[G7]");
            if (safetyReply(warning, language, storage).equals(shown)) {
                storageContext = storage;
                safetyContext = warning;
                return;
            }
        }
        if (RecipeAnswer.preflight(q, meal) != null
                || RecipeAnswer.localized(RecipeAnswer.INSTRUCTION_WARNING, language).equals(shown)) return;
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
            if (turn.question.length() > 300 || RecipeAnswer.directive(turn.question)) continue;
            String context = turn.context;
            if (context.length() > 420 || RecipeAnswer.directive(context)) context = "";
            result.put(new JSONObject().put("question", turn.question).put("shown", context));
        }
        return result;
    }

    private void addCookingLimits(JSONObject input) throws JSONException {
        JSONObject limits = new JSONObject();
        for (String key : new String[]{"diet_filters", "excluded_ingredients"}) {
            JSONArray values = prefix.optJSONArray(key);
            if (values != null && values.length() != 0) limits.put(key, values);
        }
        if (limits.length() != 0) input.put("applied_limits", limits);
    }

    private boolean respectsConstraints(String reply, String question, List<Turn> turns) throws JSONException {
        if (!RecipeAnswer.respectsConstraints(reply, question)) return false;
        for (Turn turn : turns)
            if (!RecipeAnswer.respectsConstraints(reply, turn.question)) return false;
        JSONArray excluded = prefix.optJSONArray("excluded_ingredients");
        if (excluded != null) for (int i = 0; i < excluded.length(); i++) {
            String name = excluded.getString(i);
            if (!RecipeAnswer.respectsConstraints(reply, "exclude " + name)) return false;
            for (String[] alias : ZH_INGREDIENTS)
                if (alias[1].equalsIgnoreCase(name) && Pattern.compile(alias[0]).matcher(reply).find()) return false;
        }
        JSONArray filters = prefix.getJSONArray("diet_filters");
        for (int i = 0; i < filters.length(); i++) {
            String filter = filters.getString(i);
            if (!filter.equals("vegan") && !filter.equals("vegetarian")
                    && !RecipeAnswer.respectsConstraints(reply, "exclude " + filter)) return false;
        }
        return true;
    }

    private static int stepNumber(String value) {
        if (value.charAt(0) <= '9') return Integer.parseInt(value);
        String numerals = "零一二三四五六七八九";
        int tens = value.indexOf('十');
        if (tens < 0) return numerals.indexOf(value.charAt(0));
        return (tens == 0 ? 1 : numerals.indexOf(value.charAt(0))) * 10
                + (tens + 1 == value.length() ? 0 : numerals.indexOf(value.charAt(tens + 1)));
    }

    private String mandarinAmount(String part, Turn prior) throws JSONException {
        String text = part.replaceFirst("[嗎吗呢呀啊 ]+$", "");
        Matcher quantity = ZH_QUANTITY.matcher(text);
        if (!quantity.matches()) return null;
        String subject = (quantity.group(1) == null ? quantity.group(2) : quantity.group(1)).trim()
                .replaceFirst("^(?:[請请][問问]\\s*|(?:[食菜][譜谱]|原方)(?:[裡里中上](?:的)?|的)?\\s*)+", "");
        if (subject.matches("(?:它|[這这那][個个種种]|[這这那][項项])") && prior != null
                && prior.ingredient != null)
            return cited(prior.ingredient, evidence.getString(prior.ingredient));
        for (String[] alias : ZH_INGREDIENTS) {
            if (subject.matches(alias[0])) {
                subject = alias[1];
                break;
            }
        }
        return passages.ingredientAmount(subject);
    }

    private String mandarinStep(String part, String focus, boolean time, boolean temperature) {
        Matcher step = ZH_STEP.matcher(part);
        if (step.find()) {
            String id = "S" + stepNumber(step.group(1));
            return step.find() ? null : id;
        }
        if (ZH_NEXT.matcher(part).find())
            return focus == null ? null : "S" + (Integer.parseInt(focus.substring(1)) + 1);
        if (focus != null && ZH_FOLLOW.matcher(part).find()) return focus;
        for (String[] action : ZH_ACTIONS) {
            if (!Pattern.compile(action[0]).matcher(part).find()) continue;
            Pattern verb = Pattern.compile(action[1], Pattern.CASE_INSENSITIVE);
            String found = null;
            for (int i = 1; evidence.has("S" + i); i++) {
                String id = "S" + i, excerpt = evidence.optString(id);
                if (!(verb.matcher(excerpt).find() || Pattern.compile(action[0]).matcher(excerpt).find())
                        || time && !SOURCE_TIME.matcher(excerpt).find()
                        || temperature && !SOURCE_TEMP.matcher(excerpt).find()) continue;
                if (found != null) return null;
                found = id;
            }
            return found;
        }
        return null;
    }

    private String mandarinQuote(String id) throws JSONException {
        if (id == null || !evidence.has(id)) return null;
        String text = evidence.getString(id);
        if (RecipeAnswer.directive(text)
                || id.startsWith("S") && RecipeAnswer.unsafeProse(RecipeAnswer.normalized(text))) return null;
        return cited(id, text);
    }

    private JSONObject mandarinAnswer(String question, String current, RecipeAnswer.Language language,
            List<Turn> completed, Generator generator, long start) throws Exception {
        JSONObject run = new JSONObject();
        Turn prior = completed.isEmpty() ? null : completed.get(completed.size() - 1);
        String focus = prior == null || prior.passage == null ? null : prior.passage.id;
        if (focus == null && prior != null) {
            Matcher quote = QUOTED_STEP.matcher(prior.context);
            while (quote.find()) focus = quote.group(1);
        }
        String unknown = RecipeAnswer.localized(RecipeAnswer.UNKNOWN, language);
        String clarify = language.zh("你指的是食譜裡的哪個步驟或食材？", "你指的是食谱里的哪个步骤或食材？");
        String original = language.zh("以下是原食譜的資料。更改後的結果尚未核對。", "以下是原食谱的信息。更改后的结果尚未核对。");
        String uncertain = language.zh("我無法可靠回答這個問題。", "我无法可靠回答这个问题。");
        Set<String> answer = new LinkedHashSet<>();
        List<String> open = new ArrayList<>();
        String context = "", ingredient = null;
        boolean follow = prior != null && ZH_FOLLOW.matcher(current).find();
        boolean change = ZH_CHANGE.matcher(current).find() || follow && prior.change;
        String[] parts = current.split("[?？。;；]+");
        if (parts.length > 4) return result(run, question, clarify, null, start);
        for (String part : parts) {
            part = part.trim();
            if (part.isEmpty()) continue;
            String fields = part.matches(".*(?:推[薦荐]|[適适]合我|[選选][這这]道|符合我的[需條条]).*") ? "RDPB" : "";
            if (fields.isEmpty()) {
                fields = (RecipeAnswer.ZH_DIET.matcher(part).find() ? "D" : "")
                        + (RecipeAnswer.ZH_PANTRY.matcher(part).find() ? "P" : "")
                        + (RecipeAnswer.ZH_BUDGET.matcher(part).find() ? "B" : "");
            }
            if (fields.isEmpty() && part.matches(".*(?:食材清[單单]|(?:哪些|需要[什甚][麼么])食材|[什甚][麼么]材料).*"))
                fields = "I";
            if (!fields.isEmpty()) {
                if (change) answer.add(original);
                for (int i = 0; i < fields.length(); i++) {
                    String quote = mandarinQuote(fields.substring(i, i + 1));
                    answer.add(quote == null ? unknown : quote);
                }
                continue;
            }
            boolean time = ZH_TIME.matcher(part).find(), temperature = ZH_TEMP.matcher(part).find();
            boolean amount = !time && !temperature && (ZH_QUANTITY.matcher(part.replaceFirst("[嗎吗呢呀啊 ]+$", "")).matches()
                    || part.matches("^(?:那[麼么]?)?(?:要用|要放|要加)?(?:多少|用量)[呢嗎吗 ]*$"));
            if (amount) {
                String quote = change ? null : mandarinAmount(part, prior);
                if (quote == null && !change && prior != null && prior.ingredient != null
                        && part.matches("^(?:那[麼么]?)?(?:要用|要放|要加)?(?:多少|用量)[呢嗎吗 ]*$"))
                    quote = mandarinQuote(prior.ingredient);
                answer.add(quote == null ? (change ? uncertain : unknown) : quote);
                if (quote != null) {
                    ingredient = ingredient == null ? singleIngredient(quote) : "";
                    context = quote;
                }
                continue;
            }
            boolean overview = ZH_OVERVIEW.matcher(part).find() && !ZH_STEP.matcher(part).find()
                    && !ZH_NEXT.matcher(part).find();
            if (time || temperature || overview || ZH_STEP.matcher(part).find()
                    || ZH_NEXT.matcher(part).find() || ZH_SOURCE.matcher(part).find()) {
                if (change) {
                    answer.add(uncertain);
                    continue;
                }
                String id = overview && !time && !temperature ? "S1" : mandarinStep(part, focus, time, temperature);
                String quote = mandarinQuote(id);
                if (quote == null) {
                    answer.add(id == null ? clarify : unknown);
                } else {
                    answer.add(quote);
                    context = quote;
                    focus = id;
                    if (time && !SOURCE_TIME.matcher(quote).find() || temperature && !SOURCE_TEMP.matcher(quote).find())
                        answer.add(unknown);
                    if (overview && !time && !temperature) {
                        for (int i = 2; i <= 3; i++) {
                            String next = mandarinQuote("S" + i);
                            if (next == null) break;
                            answer.add(next);
                            context = next;
                            focus = "S" + i;
                        }
                        if (evidence.has("S" + (Integer.parseInt(focus.substring(1)) + 1)))
                            answer.add(language.zh("可以接著問下一步。", "可以接着问下一步。"));
                    }
                }
                continue;
            }
            open.add(part);
        }
        if (!open.isEmpty()) {
            String topic = TextUtils.join("？", open);
            boolean conversation = answer.isEmpty() && open.size() == 1 && ZH_TALK.matcher(topic).find()
                    && !topic.matches(".*(?:食材|怎[麼么]|如何|[烤炒煮蒸]).*");
            JSONObject input = new JSONObject().put("mode", conversation ? "conversation" : "advice")
                    .put("language", language == RecipeAnswer.Language.TRADITIONAL ? "zh-Hant" : "zh-Hans")
                    .put("current_question", topic);
            String guide = null;
            if (!conversation) {
                addCookingLimits(input);
                // Match this question independently. Earlier advice is context for generation.
                guide = passages.guideFor(topic, follow ? prior.topic : "", meal.getString("name"));
                if (guide != null && (!respectsConstraints(passages.guideText(guide), current, completed)
                        || !respectsConstraints(passages.guideText(guide, language), current, completed))) guide = null;
                StringBuilder ingredientNames = new StringBuilder(topic);
                for (String[] alias : ZH_INGREDIENTS)
                    if (Pattern.compile(alias[0]).matcher(topic).find()) ingredientNames.append(' ').append(alias[1]);
                input.put("relevant_ingredients", passages.ingredientContext(ingredientNames.toString(), ""));
            }
            if (follow && focus != null) {
                String quote = mandarinQuote(focus);
                if (quote != null) input.put("relevant_passages", new JSONObject().put(focus, evidence.getString(focus)));
            }
            String reply = null;
            if (guide != null) {
                // A translated publication is authoritative as an excerpt. Use it directly.
                // Keep its text in history so a follow-up can reason about the actual technique.
                context = passages.guideText(guide, language);
                answer.add(cited(guide, context));
            } else {
                run = generator.generate(meal.getString("name"), follow ? modelHistory(Collections.singletonList(prior)) : new JSONArray(),
                        input.toString());
                reply = RecipeAnswer.openReply(run.optString("raw"), language);
            }
            if (guide == null && (reply == null || !respectsConstraints(reply, current, completed)
                    || !conversation && reply.matches("^(?:可以|行|是的|[當当]然|[沒没][問问][題题])[。.!?]+$"))) {
                answer.add(uncertain);
            } else if (reply != null) {
                if (conversation) run.put("answer_kind", "conversation");
                else run.put("advice", reply);
                answer.add(reply);
                if (context.isEmpty()) context = reply;
            }
            if (change && !context.isEmpty()) answer.add(language.zh(
                    "食材替換或做法調整後，尚未核對預算、庫存及飲食限制。",
                    "食材替换或做法调整后，尚未核对预算、库存及饮食限制。"));
        }
        if (answer.isEmpty()) answer.add(clarify);
        return result(run, question, TextUtils.join("\n\n", answer), null,
                "".equals(ingredient) ? null : ingredient, current, context, change, start);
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
        RecipeAnswer.Language language = RecipeAnswer.language(current);
        if (language == RecipeAnswer.Language.UNCERTAIN)
            return result(run, question, "I’m not sure I understood the question. Please try English or Mandarin.\n"
                    + "我不確定是否理解你的問題，請試著用中文或英文提問。", null, start);
        if (language.mandarin()) return mandarinAnswer(question, current, language, completed, generator, start);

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
            boolean explicitSource = SOURCE_REQUEST.matcher(part).find() || RecipePassages.asksForStepText(part) || RecipePassages.namedStep(part)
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
                addCookingLimits(input);
                String earlier = follow ? prior.topic : "";
                JSONArray ingredients = passages.ingredientContext(topic, earlier);
                input.put("relevant_ingredients", ingredients);
                if (follow) input.put("previous_cooking_question", earlier);
                guide = passages.guideFor(topic, earlier, meal.getString("name"));
                if (guide != null && !respectsConstraints(passages.guideText(guide), current, completed)) guide = null;
                if (guide != null) input.put("cooking_reference", passages.guideText(guide));
                if (!follow && !swap && ingredients.length() == 0)
                    input.put("relevant_passages", RecipePassages.json(passages.adviceContext(topic, focus)));
            }
            JSONArray turns = follow ? modelHistory(Collections.singletonList(prior)) : new JSONArray();
            run = generator.generate(meal.getString("name"), turns, input.toString());
            String reply = RecipeAnswer.openReply(run.optString("raw"));
            if (reply != null && !respectsConstraints(reply, current, completed)) reply = null;
            if (guide != null && reply != null)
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
