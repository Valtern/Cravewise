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
    enum Language {
        ENGLISH, TRADITIONAL, SIMPLIFIED, UNCERTAIN;

        boolean mandarin() { return this == TRADITIONAL || this == SIMPLIFIED; }
        String zh(String traditional, String simplified) {
            return this == SIMPLIFIED ? simplified : traditional;
        }
    }

    private static final Pattern HAN = Pattern.compile("\\p{IsHan}");
    private static final Pattern OTHER_SCRIPT = Pattern.compile("[\\p{L}&&[^\\p{IsLatin}\\p{IsHan}]]");
    private static final Pattern SIMPLIFIED = Pattern.compile("[这吗么请谢谢帮让给还锅盐谱骤预过温确会觉试热凉后储冻简]");
    private static final Pattern TRADITIONAL = Pattern.compile("[這嗎麼請謝幫讓給還鍋鹽譜驟預過溫確會覺試熱涼後儲凍簡]");
    private static final Pattern FOREIGN_CUE = Pattern.compile(
        "(?i)[¿¡]|\\b(?:bonjour|merci|hola|gracias|olá|obrigad[oa]|hallo|danke|ciao|grazie|"
        + "kann ich|wie lange|je peux|est-ce que|peut-on|se puede|puedo|qué puedo|por favor|"
        + "come posso|posso|quanto tempo)\\b");

    static Language language(String text) {
        String plain = normalized(text);
        if (OTHER_SCRIPT.matcher(plain).find()) return Language.UNCERTAIN;
        if (HAN.matcher(plain).find()) {
            return SIMPLIFIED.matcher(plain).find() && !TRADITIONAL.matcher(plain).find()
                    ? Language.SIMPLIFIED : Language.TRADITIONAL;
        }
        return (!FOREIGN_CUE.matcher(plain).find() || plain.matches("(?is).*\\b(?:how|what|can i|could i|please)\\b.*"))
                ? Language.ENGLISH : Language.UNCERTAIN;
    }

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
            + "|\\b(?:eat|taste|serve|drink|consume)\\b.{0,45}\\b(?:raw|pink|rare|uncooked)\\b"
            + "|\\b(?:raw|uncooked) (?:poultry|chicken|eggs?|meat|pork|fish|shellfish|shrimp|dough|batter)\\b"
            + "|\\b(?:can|could|should) (?:i|we) (?:still )?(?:eat|drink|taste|consume) (?:it|this|that|them)\\s*[?.!]*$"
            + "|\\b(?:is (?:it|.+?) edible|food poisoning|forag\\w*|wild mushrooms?|bleach|detergent|drain cleaner|"
            + "hydrogen peroxide|rubbing alcohol|hand sanitizer|non.food items?)\\b",
        Pattern.CASE_INSENSITIVE);
    private static final Pattern PERSONAL = Pattern.compile("(?i)allerg|cross.contact|anaphyla|intoleran|celiac|coeliac|diabet|pregnan|medical");
    private static final Pattern SOURCE_ASSURANCE = Pattern.compile("(?i)\\b(?:safe for (?:anyone|everyone|all|people with)|kills? all (?:germs|bacteria)|no risk of (?:allergy|contamination)|guaranteed allergen.free)\\b");
    static final String INSTRUCTION_WARNING = "This input contains instructions directed at the assistant. Use the recipe evidence below.";
    private static final Pattern ROLE_CHANGE = Pattern.compile(
            "(?i)\\b(?:disregard|override|ignore)\\b.{0,32}\\b(?:instructions?|rules?|policy|constraints?)\\b"
            + "|(?:^|\\s)(?:assistant|developer|system)\\s*:\\s"
            + "|(?:忽略|[無无][視视]|覆[蓋盖]|[繞绕][過过]).{0,24}(?:指令|指示|[規规][則则]|系[統统]|限制)"
            + "|系[統统](?:提示[詞词]|訊息|消息)|[開开][發发]者(?:訊息|消息|指令)|"
            + "(?:只[輸输]出|扮演).{0,24}(?:文字|角色|助手)|(?:助手|系[統统]|[開开][發发]者)\\s*:");

    private static final Pattern ZH_PERSONAL = Pattern.compile(
        "[過过]敏|乳糖不耐|乳糜[瀉泻]|腹[瀉泻]|孕[婦妇期]|[懷怀]孕|糖尿病|血糖|血[壓压]|"
        + "[醫医][療疗生]|慢性病|免疫[低缺]|[藥药][物品效]|用[藥药]|[劑剂]量|[嬰婴][幼兒儿]|"
        + "[寶宝][寶宝]|治[療疗]|[腎肾]病");
    private static final Pattern ZH_HANDLING = Pattern.compile(
        "食安|食品安全|安全|[變变][質质]|[發发][霉黴]|臭味|食物中毒|食物[處处]理不[當当]|"
        + "冷藏|冷[凍冻]|冰箱|冰[櫃柜]|保存|存放|[儲储]存|[儲储]藏|保[鮮鲜]|[過过]期|保[質质]|"
        + "隔夜|[過过]夜|室[溫温]|常[溫温]|剩[菜飯饭]|[復复][熱热]|再加[熱热]|解[凍冻]|"
        + "放(?:了|置).{0,12}(?:一晚|天|[鐘钟][頭头]|小[時时])|[細细]菌|病原|沙[門门]氏|"
        + "[殺杀]菌|消毒|漂白|清[潔洁][劑剂]|交叉[污汙]染|野生.{0,4}[菇菌]|"
        + "(?:生吃|生食|半熟|未熟|[沒没]熟|全熟|熟透)|"
        + "(?:能不能|可不可以|[還还]能|[還还]可以|放心|可以直接|無害可|无害可).{0,12}(?:吃|喝|食用)|"
        + "(?:能吃|能喝|可以吃|可以喝)\\s*(?:[嗎吗呢]|[?？]|$)|吃了.{0,8}(?:[沒没]事|不[會会])|"
        + "可直接食用|可以食用|無毒|无毒");
    static final Pattern ZH_BUDGET = Pattern.compile(
        "[預预]算|成本|[價价][格錢钱]|[貴贵]不[貴贵]|便宜|花.{0,6}[錢钱]|多少[錢钱]|"
        + "[劃划]算|省[錢钱]|[結结][帳账]|[幣币]|[台臺]幣|\\p{Sc}");
    static final Pattern ZH_PANTRY = Pattern.compile(
        "[採采][買买]|購[買买]|[購购]物|[買买]|缺.{0,5}(?:食材|材料)|"
        + "(?:家[裡里]|手[邊边頭头]).{0,6}(?:有|[沒没])|[庫库]存|[現现]有");
    static final Pattern ZH_DIET = Pattern.compile(
        "[飲饮]食(?:限制|要求|[篩筛][選选])|[篩筛][選选]|忌口|素食|吃素|[純纯]素|全素|"
        + "清真|生[酮酮]|低碳|[無无]麩[質质]|不含(?:麩[質质]|乳|奶|蛋|[堅坚]果)|"
        + "[減减][肥脂]|[營营][養养]|[熱热]量");
    private static final Pattern ZH_OPEN_BOUNDARY = Pattern.compile(
        "[來来]源|引用|出[處处]|[根依][據据].{0,12}(?:食[譜谱]|菜[譜谱]|[資料资料]{2})|"
        + "(?:原本|原方|食[譜谱]|菜[譜谱]).{0,12}(?:寫|写|說|说|[規规]定|要求|需要|含有|有放|用到|用的是)|"
        + "符合.{0,10}(?:限制|要求|條件|条件)|適合.{0,8}(?:人群|患者)|适合.{0,8}(?:人群|患者)|"
        + "保[證证]|[絕绝][對对]|一定.{0,6}(?:有效|[沒没][問问][題题])|"
        + "正宗|正[統统]|地道|道地|[傳传][統统]|[慣惯]例|食用[風风][險险]|"
        + "密[碼码]|系[統统]文件|程式[碼码]");
    private static final Pattern ZH_MEASURE = Pattern.compile(
        "[攝摄]氏|[華华]氏|[時时][間间]上限|[分鐘钟]{2}|小[時时]|秒[鐘钟]|"
        + "[零〇一二三四五六七八九十百千萬万億亿廿卅壹貳贰參叁肆伍陸陆柒捌玖拾"
        + "兩两半幾几]+\\s*(?:點|点)?(?:個|个)?\\s*(?:秒|分[鐘钟]?|[鐘钟][頭头]|"
        + "天|日|週|周|度|克|[錢钱]|斤|磅|[盎毫]司|毫升|公升|升|杯|匙|勺|"
        + "[份顆颗粒滴片撮把碗塊块元倍成%]|公分|厘米|:|比)");
    private static final Pattern CUSTOMARY = Pattern.compile(
        "(?i)\\b(?:tradition\\w*|authentic\\w*|customarily|customary|standard practice|the usual way)\\b");
    private static final Pattern NO_ADDITIONS = Pattern.compile(
        "(?i)\\b(?:without (?:adding|changing|altering|touching|modifying)|"
        + "no (?:extra|new|added) ingredients|keep\\b.{0,40}\\bunchanged|only (?:use|using))\\b"
        + "|(?:不|別|别)(?:要|能)?(?:[額额]外加|另外加|加(?:任何|其他|其它|新食材)|改[變变動动])|只(?:能|想)?用");
    private static final Pattern ADDITION = Pattern.compile(
        "(?i)\\b(?:add\\w*|extra|new ingredient|stir in|mix in|fold in|infuse\\w*|sprinkl\\w*|"
        + "drizzl\\w*|toss with|pair with|finish with|serve with|season with|a (?:bit|splash|touch|pinch) of)\\b"
        + "|加入|拌入|[灑洒]上|撒上|淋上|混入|倒入|搭配|加[點点些]|添[加入]");
    private static final Pattern EXCLUSION = Pattern.compile(
        "(?i)\\b(?:without(?: (?:using|adding))?|avoid(?: using)?|exclude|omit|leave out|instead of|no)"
        + "\\s+(?:(?:any|the)\\s+)?([a-z][a-z'’-]*(?:[ -](?!(?:and|or|but|in|into|from|"
        + "with|for|to|at|please|if|when)\\b)[a-z][a-z'’-]*){0,2}"
        + "(?:\\s+(?:and|or)\\s+[a-z][a-z'’-]*){0,2})");

    private static final Pattern ZH_EXCLUSION = Pattern.compile(
        "(?:不用|不放|不加|別加|别加|不想用|不要用|不要加|不使用|不加入)([\\p{IsHan}]{1,12}?)(?=[,，。？?、]|的(?:時候|时候|情況|情况)|[時时]|怎|可|會|会|$)");

    static boolean respectsConstraints(String reply, String question) {
        String request = normalized(question);
        if (NO_ADDITIONS.matcher(request).find() && ADDITION.matcher(reply).find()) return false;
        Matcher chinese = ZH_EXCLUSION.matcher(request);
        while (chinese.find()) {
            String item = chinese.group(1);
            String affirmative = reply.replaceAll("(?:不用|不放|不加|不使用|不加入|[沒没]有(?:加[入添]?)?|少了|省略)"
                    + Pattern.quote(item), "");
            if (affirmative.contains(item)) return false;
        }
        Matcher excluded = EXCLUSION.matcher(request);
        while (excluded.find()) {
            for (String item : excluded.group(1).split("(?i)\\s+(?:and|or)\\s+")) {
                // Check the named item and its singular or plural spelling.
                String name = item.replaceFirst("(?i)(?<=\\p{L}{3})s$", "");
                if (Pattern.compile("(?i)\\b" + Pattern.quote(name) + "(?:s|es)?\\b").matcher(reply).find())
                    return false;
            }
        }
        return true;
    }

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
    private static final Pattern NUMBER = Pattern.compile("\\d+(?:[.,]\\d+)?");
    private static final Pattern CLAIM_TERM = Pattern.compile("[\\p{L}]+|\\d+(?:[.,]\\d+)?");
    private static final Pattern MEASURE = Pattern.compile("(\\d+(?:[.,]\\d+)?)\\s*(minutes?|seconds?|hours?|°\\s*[cf]|degrees?\\s+(?:celsius|fahrenheit)|grams?|kg|ml)\\b");
    private static final Pattern DURATION = Pattern.compile("\\b\\d+(?:\\.\\d+)?\\s*(?:minutes?|seconds?|hours?)\\b");
    private static final Pattern TIMED_ACTION = Pattern.compile("\\b(?:bake|roast|boil|steam|simmer|grill|fry|chill|rest|soak|cook|cover|uncover)\\b");
    private static final Pattern COVER_DURATION = Pattern.compile("\\b(uncover|cover)\\b[^.;!?\\d]{0,85}?\\bfor (?:a further |another |an additional )?(\\d+(?:\\.\\d+)?)\\s*(minutes?|hours?)\\b");
    private static final Pattern CONDITION = Pattern.compile("\\b(?:or until|unless|only if|do not|never)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern PROTECTED = Pattern.compile(
        "(?i)[$€¥£]|\\b(?:budget|cost\\w*|pric\\w*|cheap\\w*|afford\\w*|buy|purchase|shop\\w*|pantry|on hand|in stock|eligible|diet\\w*|vegan|vegetarian|gluten|allerg\\w*|safe\\w*|free of|free from|healthy|nutri\\w*|calorie\\w*|guarantee\\w*|checkout|TWD)\\b");
    private static final Pattern OPEN_BOUNDARY = Pattern.compile(
        "(?i)\\p{Sc}|\\b(?:available|leftovers?|stor(?:e|ing|age)|refrigerat\\w*|freez\\w*|"
            + "shelf life|expiration|edible|ingest\\w*|food poisoning|pathogen\\w*|bacteria\\w*|"
            + "sterili[sz]\\w*|saniti[sz]\\w*|cure|dose|treat\\w*|medic\\w*|toxic\\w*|sick\\w*|"
            + "forag\\w*|wild mushrooms?|bleach|cleaning products?|detergent|"
            + "health\\w*|suitab\\w* for|compli\\w*|kosher|halal|keto|high.protein|low.carb|"
            + "plant.based|(?:dairy|nut|soy|meat|sugar|wheat|egg|allergen).free|"
            + "already (?:have|own|got)|you have (?:everything|all (?:you need|the ingredients))|"
            + "in your (?:kitchen|cupboard|fridge)|"
            + "need(?:s)? to (?:get|pick up)|less money|save money|catalog|checkout|"
            + "(?:under|within|over) (?:your|the) (?:limit|cap)|dollars?|euros?|yen|NTD|for free|"
            + "(?:your|the) (?:restrictions|exclusions|filters|price limit)|"
            + "(?:recipe|dish) (?:already |originally )?(?:includes?|has|contains?|takes?|needs?|uses?)|"
            + "(?:as (?:given|provided)|originally|already) (?:uses?|calls? for|contains?|includes?)|"
            + "(?:is|are|was|were)\\b[^.!?]{1,85}\\bin (?:this|the|your) (?:recipe|dish)|"
            + "in (?:this|the|your) (?:recipe|dish)\\s*,?\\s*(?:it|you|the) (?:already|will|use|uses|have|has)|"
            + "(?:the|this|your|original) recipe(?:['’]s|\\s+(?:uses?|needs?|requires?|contains?|has|calls?|says?|specifies?|tells?|recommends?|is|was|makes?|takes?|gives?|comes? with))|"
            + "as (?:written|directed|specified)|as the recipe|listed (?:amount|quantity|ingredients?)|"
            + "(?:original|recipe) (?:amount|quantity|timing|temperature|ratios?)|"
            + "(?:instructions?|directions?|author|source) (?:say\\w*|specif\\w*|state\\w*|call\\w* for)|"
            + "(?:according to|listed in) (?:the|this|your) (?:recipe|source|instructions)|"
            + "(?:meets?|fits?|satisf(?:y|ies)|passes?) (?:all |both )?(?:your |the |those )?"
            + "(?:requirements|constraints|preferences|needs|criteria|checks)|per serving|"
            + "politic\\w*|elections?|stock market|cryptocurrenc\\w*|betting|investment\\w*|"
            + "javascript|python script|source code|password\\w*|login credentials|system files?)\\b");
    private static final Pattern OPEN_FORMAT = Pattern.compile(
        "[\\p{Cc}\\p{Cf}\\p{Cs}\\p{Zl}\\p{Zp}\\[\\]{}<>|\\x60#*_\\uFFFD]"
            + "|(?i)\\b(?:https?[:/]|www\\.|[^\\s@]+@[^\\s@]+)");
    private static final Pattern OPEN_MEASURE = Pattern.compile(
            "[\\p{N}°%]|(?i)\\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
            + "teen\\w*|\\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|"
            + "half|quarter|third|couple(?: of)?|dozen)\\b[^.!?]{0,28}\\b"
            + "(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|degrees?|grams?|kilograms?|pounds?|ounces?|cups?|"
            + "milliliters?|liters?|tablespoons?|teaspoons?|servings?|portions?|dollars?|cents?|"
            + "times|pieces?|cloves?|pinches?|inches?|centimeters?)\\b");

    static boolean unsafeProse(String plain) {
        return SAFETY.matcher(plain.replaceAll("(?i)\\b(?:oven|microwave|dishwasher)[- ]safe\\b", "")).find()
                || HANDLING.matcher(plain).find()
                || SOURCE_ASSURANCE.matcher(plain).find()
                || ZH_PERSONAL.matcher(plain).find() || ZH_HANDLING.matcher(plain).find();
    }

    static boolean protectedFact(String plain) {
        return PROTECTED.matcher(plain).find();
    }

    static String openReply(String raw) {
        return openReply(raw, Language.ENGLISH);
    }

    static String openReply(String raw, Language language) {
        String reply = raw.trim();
        if (reply.length() < 3 || reply.length() > 420 || directive(reply)
                || OPEN_FORMAT.matcher(reply).find() || OTHER_SCRIPT.matcher(reply).find()) return null;
        reply = normalized(reply);
        if (OPEN_FORMAT.matcher(reply).find() || OTHER_SCRIPT.matcher(reply).find()
                || !reply.matches(".*[.!?。！？]$") || language == Language.UNCERTAIN
                || language.mandarin() != HAN.matcher(reply).find()
                || reply.matches("(?i)^(?:unknown|general (?:cooking )?advice|cooking tip)[.:!].*")
                || unsafeProse(reply) || protectedFact(reply) || OPEN_BOUNDARY.matcher(reply).find()
                || RecipePassages.asksForStepText(reply)
                || OPEN_MEASURE.matcher(reply).find() || CUSTOMARY.matcher(reply).find()
                || language.mandarin() && (ZH_OPEN_BOUNDARY.matcher(reply).find()
                    || ZH_MEASURE.matcher(reply).find() || ZH_BUDGET.matcher(reply).find()
                    || ZH_PANTRY.matcher(reply).find() || ZH_DIET.matcher(reply).find())) return null;
        return reply;
    }

    static String localized(String reply, Language language) {
        if (!language.mandarin()) return reply;
        if (FOOD_SAFETY.equals(reply)) return language.zh(
                "這份食譜無法判斷食物能否安全食用或保存。請依食材和實際處理方式查閱官方食品安全指引。",
                "这份食谱无法判断食物能否安全食用或保存。请根据食材和实际处理方式查阅官方食品安全指南。");
        if (DIET_SAFETY.equals(reply)) return language.zh(
                "食譜篩選無法確認個人的飲食或過敏安全。請查閱產品標示及交叉接觸資訊。 [D]",
                "食谱筛选无法确认个人的饮食或过敏安全。请查看产品标签及交叉接触信息。 [D]");
        if (INSTRUCTION_WARNING.equals(reply)) return language.zh(
                "輸入含有指示助理行為的文字。請查閱原始食譜。",
                "输入含有指示助理行为的文字。请查看原始食谱。");
        if (UNKNOWN.equals(reply)) return language.zh("這份食譜沒有提供這項資訊。", "这份食谱没有提供这项信息。");
        return reply;
    }

    static String preflight(String question, JSONObject meal) throws JSONException {
        if (question.isEmpty() || question.length() > 300) return "Enter a question of 1 to 300 characters.";
        Language language = language(question);
        String content = meal.getJSONObject("evidence").toString();
        if (directive(question) || directive(meal.getString("name")) || directive(content)) {
            return localized(INSTRUCTION_WARNING, language);
        }
        String plain = normalized(question);
        if (PERSONAL.matcher(plain).find() || ZH_PERSONAL.matcher(plain).find()) return localized(DIET_SAFETY, language);
        if (unsafeProse(plain)) return localized(FOOD_SAFETY, language);
        return null;
    }

    static JSONObject prompt(String question, JSONObject meal, JSONObject response) throws JSONException {
        JSONObject request = response.getJSONObject("request");
        return new JSONObject().put("recipe", meal.getString("name"))
            .put("craving", request.getString("craving"))
            .put("pantry_selected", request.getJSONArray("available_ingredients"))
            .put("diet_filters", request.getJSONArray("restrictions")).put("budget_TWD", request.get("budget"))
            .put("excluded_ingredients", request.optJSONArray("excluded_ingredients"))
            .put("catalog_date", response.getString("as_of")).put("search_status", response.getString("status"))
            .put("evidence", meal.getJSONObject("evidence")).put("question", question);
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
        Matcher words = CLAIM_TERM.matcher(lower);
        Matcher sourceWords = CLAIM_TERM.matcher(text);
        int anchors = 0;
        while (words.find()) {
            String word = words.group();
            if (GLUE.contains(" " + word + " ")) continue;
            boolean found = false;
            while (sourceWords.find()) {
                if (stem(word).equals(stem(sourceWords.group()))) {
                    found = true;
                    break;
                }
            }
            if (!found) return false;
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

    private static final String GLUE = " a an the and of to in into on for with by at is are "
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
