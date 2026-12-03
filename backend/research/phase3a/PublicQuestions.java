package dev.cravewise.recipeqa;

/** Fixed public replays shared by the app and ADB. */
final class PublicQuestions {
    static final String[] CASES = {"warm_dry", "warm_tin", "warm_bake", "warm_shopping", "warm_power"};
    static final String[] LABELS = {"Drying the slices", "Greasing the tin", "Covered baking", "Buying butter", "Three-question timing run"};

    static String[] get(String name) {
        switch (name) {
            case "warm_dry": return new String[]{"How should I dry the potato slices?", "What do I use for that?"};
            case "warm_tin": return new String[]{"How should I grease the tin?", "What do I use for that?"};
            case "warm_bake": return new String[]{"How long do I bake it covered?", "What happens after that?", "Does the source guarantee it will turn crispy?"};
            case "warm_shopping": return new String[]{"Which ingredient do I still need to buy?", "How much of it does the recipe call for?"};
            case "warm_power": return new String[]{"When do I remove the cover, and how long do I cook it after that?", "How do I prepare the slices before layering them?", "I want layers of potatoes with butter. How does the recipe achieve that?"};
            default: throw new IllegalArgumentException("Unknown public conversation");
        }
    }
}
