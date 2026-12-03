package dev.cravewise.recipeqa;

import android.app.Activity;
import android.content.Context;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import java.io.IOException;
import java.io.OutputStream;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.*;
import org.json.*;

public class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final ScheduledExecutorService timer = Executors.newSingleThreadScheduledExecutor();
    private LocalModel model;
    private RecipeChat chat;
    private Future<?> task;
    private int epoch;
    private JSONObject bundled, response, meal;
    private LinearLayout column;
    private Notebook notebook;
    private ScrollView scroll;
    private LinearLayout notes;
    private Button suggestion, restart, replay;
    private String[] demo;
    private int demoIndex;
    private boolean editing;
    private EditText question;
    private TextView status, searchMessage;
    private Button ask, stop;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        model = new LocalModel(this);
        try {
            bundled = new JSONObject(LocalModel.read(getAssets().open("recipes.json"), 512000));
            notebook = new Notebook(this);
            response = bundled;
            String selection = getPreferences(MODE_PRIVATE).getString("selection", "");
            if (!selection.isEmpty()) {
                JSONObject saved = new JSONObject(selection);
                response = saved.getJSONObject("response");
                detail(response.getJSONArray("recipes").getJSONObject(saved.getInt("index")));
            } else home();
        } catch (Exception e) {
            Button error = new Button(this);
            error.setText("The recipe notebook could not open. Try the public example again.");
            error.setOnClickListener(v -> { getPreferences(MODE_PRIVATE).edit().remove("selection").apply(); recreate(); });
            setContentView(error);
        }
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void page(String title) {
        scroll = new ScrollView(this);
        scroll.setFitsSystemWindows(true);
        scroll.setFillViewport(true);
        scroll.setBackground(notebook.paper());
        column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        int margin = Math.max(dp(20), (getResources().getDisplayMetrics().widthPixels - dp(640)) / 2);
        column.setPadding(margin, dp(12), margin, dp(28));
        column.setFocusableInTouchMode(true);
        scroll.addView(column);
        setContentView(scroll);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
                | android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        String subtitle = meal == null ? "Choose a recipe for your notebook." : "Recipe notebook on this phone";
        column.addView(notebook.header(title, subtitle));
        notebook.rule(column);
    }

    private TextView text(String value, int size) {
        TextView view = notebook.label(value, size, Notebook.INK, size >= 19);
        notebook.place(column, view, size >= 19 ? 18 : 9);
        return view;
    }

    private Button button(String label, View.OnClickListener action) {
        Button view = notebook.action(label, false, action);
        notebook.place(column, view, 8);
        return view;
    }

    private EditText input(String label, String value, int limit) {
        TextView name = text(label, 15);
        EditText field = new EditText(this);
        field.setId(View.generateViewId());
        name.setLabelFor(field.getId());
        field.setSingleLine(true);
        field.setMinHeight(dp(48));
        field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(limit)});
        field.setTextColor(Notebook.INK);
        field.setHintTextColor(Notebook.MUTED);
        field.setBackground(notebook.shape(Notebook.PAPER, Notebook.LINE, 6));
        field.setPadding(dp(12), dp(8), dp(12), dp(8));
        field.setText(value);
        notebook.place(column, field, 5);
        return field;
    }

    private void home() throws JSONException {
        meal = null;
        ask = stop = null;
        JSONObject r = response.getJSONObject("request");
        page(editing ? "Search settings" : "Recipe Lab");
        if (!editing) {
            text(r.getString("craving"), 22);
            String budgetText = r.isNull("budget") ? "No budget limit" : "NT$" + r.getString("budget") + " budget";
            String dietText = joined(r.getJSONArray("restrictions"));
            text(budgetText + (dietText.isEmpty() ? "" : " · " + dietText), 15);
            button("Edit search", v -> { editing = true; try { home(); } catch (JSONException ex) { finish(); } });
            results();
            return;
        }
        text("Catalog prices as of " + response.getString("as_of"), 15);
        EditText craving = input("Craving", r.getString("craving"), 300);
        EditText budget = input("Budget in NT$ · leave blank for no limit",
                r.isNull("budget") ? "" : r.getString("budget"), 12);
        budget.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        EditText pantry = input("Pantry ingredients · comma separated", joined(r.getJSONArray("available_ingredients")), 1000);
        CheckBox cookNow = new CheckBox(this);
        cookNow.setText("Cook Now · only ingredients on hand");
        cookNow.setMinHeight(dp(48));
        cookNow.setChecked(r.getBoolean("cook_now"));
        column.addView(cookNow);
        EditText excluded = input("Ingredients to exclude", joined(r.getJSONArray("excluded_ingredients")), 1000);
        EditText diet = input("Diet filters · e.g. vegetarian, dairy", joined(r.getJSONArray("restrictions")), 200);
        TextView error = text("", 15);
        error.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        Button find = button("Find matching recipes", null);
        button("Use bundled example", v -> {
            cancel();
            response = bundled;
            editing = false;
            try { home(); } catch (JSONException ex) { error.setText("Invalid bundled evidence."); }
        });
        int resultsStart = column.getChildCount();
        Runnable invalidate = () -> {
            cancel();
            while (column.getChildCount() > resultsStart) column.removeViewAt(resultsStart);
            error.setText("Find matching recipes for the edited constraints.");
            find.setEnabled(true);
        };
        android.text.TextWatcher edited = new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void afterTextChanged(android.text.Editable e) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) {
                invalidate.run();
            }
        };
        for (EditText edit : new EditText[]{craving, budget, pantry, excluded, diet}) edit.addTextChangedListener(edited);
        cookNow.setOnCheckedChangeListener((view, checked) -> invalidate.run());
        // If an edit is reverted, a new lookup must still bind it to its own result.
        find.setOnClickListener(view -> {
            try {
                JSONObject req = new JSONObject().put("craving", value(craving))
                    .put("budget", value(budget).isEmpty() ? JSONObject.NULL : value(budget))
                    .put("available_ingredients", list(value(pantry))).put("restrictions", list(value(diet)))
                    .put("excluded_ingredients", list(value(excluded))).put("cook_now", cookNow.isChecked());
                while (column.getChildCount() > resultsStart) column.removeViewAt(resultsStart);
                hideKeyboard();
                search(req, error);
            } catch (Exception e) { error.setText("Check the search fields."); }
        });
    }

    private void results() throws JSONException {
        JSONArray rows = response.getJSONArray("recipes");
        String routing = response.getString("status");
        if (routing.equals("restriction_guidance") || routing.equals("food_safety_guidance")) {
            text("The craving contains a restriction or safety question. Set a diet filter for exclusions. The catalog cannot verify personal safety.", 16);
        } else if (routing.equals("weak_match") || routing.equals("unavailable") || routing.equals("vague")) {
            text("Craving match unconfirmed. Check each recipe's ingredients and method.", 16);
        }
        text(rows.length() == 0 ? "No recipes meet these constraints."
                : "Matching recipes", 21);
        if (rows.length() > 0) text(rows.length() + " of " + response.getInt("total") + " eligible recipes", 14);
        for (int i = 0; i < rows.length(); i++) {
            JSONObject card = rows.getJSONObject(i);
            final int index = i;
            Button choice = notebook.action(card.getString("name"), i == 0, v -> {
                cancel();
                try {
                    JSONObject saved = new JSONObject().put("response", response).put("index", index);
                    getPreferences(MODE_PRIVATE).edit().putString("selection", saved.toString()).apply();
                } catch (JSONException ex) { return; }
                detail(card);
            });
            choice.setGravity(android.view.Gravity.START | android.view.Gravity.CENTER_VERTICAL);
            notebook.place(column, choice, 8);
        }
    }

    private static String joined(JSONArray items) throws JSONException {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < items.length(); i++) {
            if (i > 0) s.append(", ");
            s.append(items.getString(i));
        }
        return s.toString();
    }

    private static JSONArray list(String values) {
        JSONArray result = new JSONArray();
        for (String s : values.split(",")) if (!s.trim().isEmpty()) result.put(s.trim());
        return result;
    }

    private static String value(EditText field) { return field.getText().toString().trim(); }

    private void hideKeyboard() {
        ((InputMethodManager)getSystemService(Context.INPUT_METHOD_SERVICE))
            .hideSoftInputFromWindow(column.getWindowToken(), 0);
        column.requestFocus();
    }

    private void search(JSONObject request, TextView message) throws JSONException {
        cancel();
        int ticket = epoch;
        JSONObject original = bundled.getJSONObject("request");
        boolean same = true;
        for (String key : new String[]{"craving", "budget", "available_ingredients", "restrictions", "excluded_ingredients", "cook_now"})
            same &= request.get(key).toString().equals(original.get(key).toString());
        if (same) { response = bundled; editing = false; home(); return; }
        message.setText("Checking your constraints against the USB catalog…");
        searchMessage = message;
        task = worker.submit(() -> {
            try {
                JSONObject next = lookup(this, request, bundled.getString("catalog"));
                runOnUiThread(() -> {
                    if (ticket != epoch) return;
                    searchMessage = null;
                    response = next;
                    editing = false;
                    try { home(); } catch (JSONException e) { message.setText("Invalid recipe evidence."); }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (ticket == epoch) {
                        searchMessage = null;
                        message.setText("Could not verify these constraints. Check the filter names and the local USB catalog connection.");
                    }
                });
            }
        });
    }

    static JSONObject lookup(Context context, JSONObject request, String catalog) throws Exception {
        KeyStore paired = KeyStore.getInstance(KeyStore.getDefaultType());
        paired.load(null);
        try (InputStream pin = context.getAssets().open("catalog-cert.pem")) {
            paired.setCertificateEntry("catalog", CertificateFactory.getInstance("X.509").generateCertificate(pin));
        }
        TrustManagerFactory trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        trust.init(paired);
        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, trust.getTrustManagers(), null);
        HttpsURLConnection conn = (HttpsURLConnection)new URL("https://127.0.0.1:18763/recipes").openConnection(Proxy.NO_PROXY);
        conn.setSSLSocketFactory(tls.getSocketFactory());
        try {
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(2000);
            conn.setReadTimeout(12000);
            conn.setDoOutput(true);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type", "application/json");
            try (OutputStream stream = conn.getOutputStream()) {
                stream.write(request.toString().getBytes(StandardCharsets.UTF_8));
            }
            if (conn.getResponseCode() != 200) throw new IOException();
            JSONObject next = new JSONObject(LocalModel.read(conn.getInputStream(), 512000));
            if (!catalog.equals(next.getString("catalog"))) throw new IOException();
            JSONObject applied = next.getJSONObject("request");
            if (!request.getString("craving").trim().replaceAll("\\s+", " ").equals(applied.getString("craving"))
                    || request.isNull("budget") != applied.isNull("budget")
                    || (!request.isNull("budget") && new BigDecimal(request.getString("budget"))
                        .compareTo(new BigDecimal(applied.getString("budget"))) != 0)
                    || !applied.getString("currency").equals("TWD")
                    || request.getBoolean("cook_now") != applied.getBoolean("cook_now")
                    || !applied.getString("search_mode").equals("ordinary")
                    || !next.getString("revision").matches("[a-f0-9]{64}")) throw new IOException();
            for (String key : new String[]{"available_ingredients", "restrictions", "excluded_ingredients"}) {
                if (!normalized(request.getJSONArray(key)).equals(normalized(applied.getJSONArray(key))))
                    throw new IOException();
            }
            return next;
        } finally { conn.disconnect(); }
    }

    private static Set<String> normalized(JSONArray items) throws JSONException {
        Set<String> values = new HashSet<>();
        for (int i = 0; i < items.length(); i++) {
            String s = items.getString(i).trim().replaceAll("\\s+", " ").toLowerCase(Locale.ROOT);
            values.add(s);
        }
        return values;
    }

    private void detail(JSONObject card) {
        meal = card;
        demo = null;
        stop = suggestion = restart = replay = null;
        try {
            chat = new RecipeChat(card, response);
            page(card.getString("name"));
            button("Change recipe", v -> onBackPressed());
            String ingredients = chat.evidence.getString("I").replaceFirst("^Required ingredients: ", "");
            text(ingredients, 16);
            button("Read recipe and search facts", v -> sources(null));
            notebook.place(column, notebook.assistantIdentity(false), 18);
            notes = new LinearLayout(this);
            notes.setOrientation(LinearLayout.VERTICAL);
            column.addView(notes);
            question = input("Your question", "", 300);
            question.setHint("Ask about a step or ingredient");
            question.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEND);
            question.setOnEditorActionListener((v, action, event) -> {
                if (action != android.view.inputmethod.EditorInfo.IME_ACTION_SEND) return false;
                if (ask.isEnabled()) generate();
                return true;
            });
            ask = notebook.action("Ask on this phone", true, v -> generate());
            notebook.place(column, ask, 8);
            status = text("", 15);
            status.setTextColor(Notebook.OLIVE);
            status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            idle("");
            stop = button("Cancel answer", v -> { cancel(); idle("Answer cancelled. Your earlier notes are here."); });
            stop.setVisibility(View.GONE);
            suggestion = button("How do I start?", v -> { question.setText(suggestion.getText()); generate(); });
            restart = button("Start a new conversation", v -> { cancel(); detail(card); });
            restart.setVisibility(View.GONE);
            replay = button("Try a public conversation", v -> chooseReplay());
            replay.setVisibility(response.toString().equals(bundled.toString()) && card.optInt("id") == 103 ? View.VISIBLE : View.GONE);
            String capability = model.unavailable();
            if (capability != null) idle(capability);
        } catch (JSONException e) {
            page("Recipe evidence unavailable");
            button("Back to recipes", v -> onBackPressed());
        }
    }

    private void sources(java.util.Set<String> ids) {
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(22), dp(8), dp(22), dp(18));
        body.setBackgroundColor(Notebook.PAPER);
        java.util.List<String> keys = new java.util.ArrayList<>();
        if (ids == null) {
            for (int i = 1; chat.evidence.has("S" + i); i++) keys.add("S" + i);
            java.util.Collections.addAll(keys, "I", "P", "B", "D", "R");
        } else keys.addAll(ids);
        for (String key : keys) {
            notebook.place(body, notebook.label(sourceName(key), 14, Notebook.OLIVE, true), 12);
            TextView excerpt = notebook.label(chat.evidence.optString(key), 17, Notebook.INK, false);
            excerpt.setTextIsSelectable(true);
            notebook.place(body, excerpt, 4);
        }
        if (ids == null) {
            notebook.place(body, notebook.label("Full recipe and credits", 19, Notebook.INK, true), 18);
            TextView original = notebook.label(meal.optString("instructions"), 15, Notebook.MUTED, false);
            original.setTextIsSelectable(true);
            notebook.place(body, original, 8);
            JSONObject credit = meal.optJSONObject("attribution");
            if (credit != null) for (String key : new String[]{"credit","additional_credit","revision_url","history_url",
                    "additional_source_url","license_name","license_url","changes"})
                if (!credit.isNull(key) && !credit.optString(key).isEmpty()) {
                    TextView value = notebook.label(credit.optString(key), 14, Notebook.MUTED, false);
                    value.setTextIsSelectable(true);
                    notebook.place(body, value, 5);
                }
        }
        ScrollView sheet = new ScrollView(this);
        sheet.addView(body);
        new android.app.AlertDialog.Builder(this).setTitle(ids == null ? "Recipe sources" : "Cited evidence")
            .setView(sheet).setPositiveButton("Back to notebook", null).show();
    }

    private static String sourceName(String id) {
        switch (id) {
            case "R": return "R · Search result";
            case "B": return "B · Budget and price";
            case "P": return "P · Pantry";
            case "D": return "D · Diet filters";
            case "I": return "I · Ingredients";
            default: return id.startsWith("S") ? "Step " + id.substring(1) : "Ingredient " + id.substring(1);
        }
    }

    private void chooseReplay() {
        new android.app.AlertDialog.Builder(this).setTitle("Start a public conversation")
            .setItems(PublicQuestions.LABELS, (dialog, index) -> {
                cancel();
                detail(meal);
                demo = PublicQuestions.get(PublicQuestions.CASES[index]);
                demoIndex = 0;
                question.setText(demo[0]);
                generate();
            }).setNegativeButton("Back", null).show();
    }

    private void addNote(String q, String shown, JSONObject run, boolean publicReplay) {
        LinearLayout entry = new LinearLayout(this);
        entry.setOrientation(LinearLayout.VERTICAL);
        notebook.rule(entry);
        TextView prompt = notebook.label(q, 18, Notebook.OLIVE, true);
        prompt.setAccessibilityHeading(true);
        notebook.place(entry, prompt, 12);
        notebook.place(entry, notebook.assistantIdentity(true), 12);
        TextView answer = notebook.label(shown, 17, Notebook.INK, false);
        answer.setTextIsSelectable(true);
        notebook.place(entry, answer, 7);
        Set<String> cited = new java.util.LinkedHashSet<>();
        java.util.regex.Matcher refs = RecipeChat.CITATION.matcher(shown);
        while (refs.find()) if (chat.evidence.has(refs.group(1))) cited.add(refs.group(1));
        if (!cited.isEmpty()) {
            String label = cited.size() == 1 ? "Read " + sourceName(cited.iterator().next()) : "Read cited sources";
            notebook.place(entry, notebook.action(label, false, v -> sources(cited)), 8);
        }
        if (publicReplay) {
            String timing = String.format(Locale.ROOT, "Turn details · %.1f s", run.optLong("shown_ms") / 1000.0);
            notebook.place(entry, notebook.action(timing, false, v -> new android.app.AlertDialog.Builder(this)
                .setTitle("Public test result").setMessage("Raw model output\n" + run.optString("raw") +
                    "\n\nShown answer\n" + shown + "\n\nFirst token: " + run.optLong("first_token_wall_ms")
                    + " ms\nAnswer ready: " + run.optLong("shown_ms") + " ms\nPrompt tokens reused: " + run.optInt("cached_tokens"))
                .setPositiveButton("Close", null).show()), 8);
        }
        if (notes.getChildCount() == 12) notes.removeViewAt(0);
        notebook.place(notes, entry, 18);
        if (android.animation.ValueAnimator.areAnimatorsEnabled()) {
            entry.setAlpha(0f);
            entry.animate().alpha(1f).setDuration(140).start();
        }
        String follow = cited.contains("P") ? "What will it cost?" : cited.contains("B") ? "What do I still need to buy?"
                : cited.contains("S1") || cited.contains("S2") || cited.contains("S3") ? "What should I do next?"
                : "Which ingredients do I need?";
        suggestion.setText(follow);
        restart.setVisibility(View.VISIBLE);
        scroll.post(() -> scroll.scrollTo(0, notes.getTop() + entry.getTop() - dp(12)));
    }

    private void generate() {
        hideKeyboard();
        final int ticket = epoch;
        try {
            String q = value(question);
            final RecipeChat current = chat;
            ask.setEnabled(false);
            question.setEnabled(false);
            stop.setVisibility(View.VISIBLE);
            suggestion.setEnabled(false);
            restart.setEnabled(false);
            replay.setEnabled(false);
            status.setVisibility(View.VISIBLE);
            status.setText("Preparing your question…");
            task = worker.submit(() -> {
                try {
                    JSONObject run = current.answer(q, model, timer, stage -> runOnUiThread(() -> {
                        if (epoch == ticket) status.setText(stage);
                    }));
                    String shown = run.getString("displayed");
                    runOnUiThread(() -> {
                        if (epoch != ticket) return;
                        try { current.complete(q, shown); } catch (JSONException e) { idle("Could not add this answer."); return; }
                        question.setText("");
                        idle("");
                        addNote(q, shown, run, demo != null);
                        if (demo != null && ++demoIndex < demo.length) {
                            question.setText(demo[demoIndex]);
                            generate();
                        } else demo = null;
                    });
                } catch (Exception e) {
                    runOnUiThread(() -> { if (epoch == ticket) idle(e instanceof IOException ? e.getMessage() : "Local generation was interrupted."); });
                }
            });
        } catch (Exception e) { idle("The recipe evidence is incomplete."); }
    }

    private void idle(String message) {
        ask.setEnabled(true);
        question.setEnabled(true);
        if (stop != null) stop.setVisibility(View.GONE);
        if (suggestion != null) suggestion.setEnabled(true);
        if (restart != null) restart.setEnabled(true);
        if (replay != null) replay.setEnabled(true);
        status.setText(message);
        status.setVisibility(message.isEmpty() ? View.GONE : View.VISIBLE);
    }

    private void cancel() {
        epoch++;
        demo = null;
        searchMessage = null;
        if (task != null) task.cancel(true);
        task = null;
        model.cancel();
    }

    @Override public void onBackPressed() {
        cancel();
        if (meal == null && !editing) { super.onBackPressed(); return; }
        getPreferences(MODE_PRIVATE).edit().remove("selection").apply();
        editing = false;
        chat = null;
        try { home(); } catch (JSONException e) { finish(); }
    }
    @Override protected void onPause() {
        boolean answering = ask != null && !ask.isEnabled();
        TextView interruptedSearch = searchMessage;
        cancel();
        if (answering) idle("Interrupted. You can ask again.");
        if (interruptedSearch != null) interruptedSearch.setText("Search interrupted. Find matching recipes to try again.");
        super.onPause();
    }
    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (level == TRIM_MEMORY_RUNNING_LOW || level == TRIM_MEMORY_RUNNING_CRITICAL || level >= TRIM_MEMORY_BACKGROUND) {
            TextView interruptedSearch = searchMessage;
            cancel();
            if (meal != null && ask != null) idle("The phone released the model to free memory. Your notes are here.");
            if (interruptedSearch != null) interruptedSearch.setText("Search interrupted. Find matching recipes to try again.");
        }
    }

    @Override protected void onDestroy() {
        cancel();
        worker.shutdownNow();
        timer.shutdownNow();
        super.onDestroy();
    }
}
