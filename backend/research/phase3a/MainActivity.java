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
    private Future<?> task;
    private int epoch;
    private JSONObject bundled, response, meal;
    private LinearLayout column;
    private EditText question;
    private TextView status;
    private Button ask, stop;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        model = new LocalModel(this);
        try {
            bundled = new JSONObject(LocalModel.read(getAssets().open("recipes.json"), 512000));
            response = bundled;
            home();
        } catch (Exception e) {
            page("Recipe lab");
            text("The bundled recipe evidence is unavailable.", 16);
        }
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void page(String title) {
        ScrollView scroll = new ScrollView(this);
        scroll.setFitsSystemWindows(true);
        column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setPadding(dp(20), dp(16), dp(20), dp(28));
        column.setFocusableInTouchMode(true);
        scroll.addView(column);
        setContentView(scroll);
        TextView heading = text(title, 26);
        heading.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
    }

    private TextView text(String value, int size) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setPadding(0, dp(3), 0, dp(5));
        column.addView(view);
        return view;
    }

    private Button button(String label, View.OnClickListener action) {
        Button view = new Button(this);
        view.setAllCaps(false);
        view.setText(label);
        view.setMinHeight(dp(48));
        view.setOnClickListener(action);
        column.addView(view);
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
        field.setText(value);
        column.addView(field);
        return field;
    }

    private void home() throws JSONException {
        meal = null;
        ask = stop = null;
        JSONObject r = response.getJSONObject("request");
        page("Find a recipe");
        text("Public research catalog · prices as of " + response.getString("as_of"), 15);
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
        JSONArray rows = response.getJSONArray("recipes");
        String routing = response.getString("status");
        if (routing.equals("restriction_guidance") || routing.equals("food_safety_guidance")) {
            text("The craving contains a restriction or safety question. Set a diet filter for exclusions. The catalog cannot verify personal safety.", 16);
        } else if (routing.equals("weak_match") || routing.equals("unavailable") || routing.equals("vague")) {
            text("Craving match unconfirmed. Check each recipe's ingredients and method.", 16);
        }
        text(rows.length() == 0 ? "No recipes meet these constraints."
                : "Showing " + rows.length() + " of " + response.getInt("total") + " eligible recipes", 17);
        for (int i = 0; i < rows.length(); i++) {
            JSONObject card = rows.getJSONObject(i);
            button(card.getString("name"), v -> { cancel(); detail(card); });
        }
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
        if (same) { response = bundled; home(); return; }
        message.setText("Checking your constraints against the USB catalog…");
        task = worker.submit(() -> {
            try {
                JSONObject next = lookup(this, request, bundled.getString("catalog"));
                runOnUiThread(() -> {
                    if (ticket != epoch) return;
                    response = next;
                    try { home(); } catch (JSONException e) { message.setText("Invalid recipe evidence."); }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (ticket == epoch) message.setText("Could not verify these constraints. Check the filter names and the local USB catalog connection.");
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
        try {
            page(card.getString("name"));
            button("Back to recipes", v -> onBackPressed());
            text("Recipe evidence · " + response.getString("as_of"), 15);
            JSONObject facts = card.getJSONObject("evidence");
            for (String id : new String[]{"B", "P", "D", "I"}) text("[" + id + "] " + facts.getString(id), 16);
            question = input("Ask about this recipe", "", 300);
            question.setHint("How do I prepare it?");
            ask = button("Ask on this device", v -> generate());
            stop = button("Cancel answer", v -> { cancel(); idle("Cancelled. Recipe evidence is still available."); });
            stop.setVisibility(View.GONE);
            status = text("", 17);
            status.setTextIsSelectable(true);
            status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            question.addTextChangedListener(new android.text.TextWatcher() {
                public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
                public void afterTextChanged(android.text.Editable e) {}
                public void onTextChanged(CharSequence s, int start, int before, int count) { status.setText(""); }
            });
            String capability = model.unavailable();
            if (capability != null) status.setText(capability);
            text("Source instructions", 21);
            for (int i = 1; facts.has("S" + i); i++) text("[S" + i + "] " + facts.getString("S" + i), 16);
            Button source = button("Show full recipe and credits", null);
            source.setOnClickListener(v -> {
                source.setVisibility(View.GONE);
                text(card.optString("instructions"), 16).setTextIsSelectable(true);
                JSONObject a = card.optJSONObject("attribution");
                if (a != null) for (String key : new String[]{"credit","additional_credit","revision_url","history_url",
                        "additional_source_url","license_name","license_url","changes"})
                    if (!a.isNull(key) && !a.optString(key).isEmpty()) text(a.optString(key), 14).setTextIsSelectable(true);
            });
        } catch (JSONException e) {
            page("Recipe evidence unavailable");
            button("Back to recipes", v -> onBackPressed());
        }
    }

    private void generate() {
        cancel();
        hideKeyboard();
        final int ticket = epoch;
        try {
            String q = value(question);
            String reason = RecipeAnswer.preflight(q, meal);
            if (reason == null) reason = model.unavailable();
            if (reason != null) { idle(reason); return; }
            final JSONObject prompt = RecipeAnswer.prompt(q, meal, response);
            final JSONObject evidence = meal.getJSONObject("evidence");
            ask.setEnabled(false);
            question.setEnabled(false);
            stop.setVisibility(View.VISIBLE);
            status.setText("Checking the model and reading this recipe on your device…");
            task = worker.submit(() -> {
                String answer;
                try {
                    JSONObject run = model.generate(prompt, timer);
                    String rendered = RecipeAnswer.render(run.getString("raw"), evidence, q);
                    answer = "On-device answer\n" + rendered;
                } catch (Exception e) {
                    answer = "Local generation could not finish. Use the recipe evidence below.";
                }
                String done = answer;
                runOnUiThread(() -> { if (epoch == ticket) idle(done); });
            });
        } catch (Exception e) { idle("The recipe evidence is incomplete."); }
    }

    private void idle(String message) {
        ask.setEnabled(true);
        question.setEnabled(true);
        stop.setVisibility(View.GONE);
        status.setText(message);
    }

    private void cancel() {
        epoch++;
        if (task != null) task.cancel(true);
        task = null;
        model.cancel();
    }

    @Override public void onBackPressed() {
        cancel();
        if (meal == null) { super.onBackPressed(); return; }
        try { home(); } catch (JSONException e) { finish(); }
    }
    @Override protected void onPause() {
        boolean running = task != null && !task.isDone();
        cancel();
        if (running && ask != null) idle("Interrupted. You can ask again.");
        super.onPause();
    }
    @Override protected void onDestroy() {
        cancel();
        worker.shutdownNow();
        timer.shutdownNow();
        super.onDestroy();
    }
}
