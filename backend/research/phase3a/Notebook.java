package dev.cravewise.recipeqa;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.*;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.Random;

/** Native counterparts of AppPalette and GrainBackground for the isolated SDK-only APK. */
final class Notebook {
    static final int PARCHMENT = 0xfff8eed6, PAPER = 0xfffcf5e4, INK = 0xff252820, OLIVE = 0xff414a2c,
        GOLD = 0xffe2aa2d, LINE = 0xffdccba7, MUTED = 0xff6d604b;
    private final Context c;
    private final Bitmap grain, mascot, tony;

    Notebook(Context c) throws IOException {
        this.c = c;
        grain = Bitmap.createBitmap(96, 96, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(grain);
        canvas.drawColor(PARCHMENT);
        Random random = new Random(41);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        for (int i = 0; i < 270; i++) {
            paint.setColor(i % 2 == 0 ? 0x15785622 : 0x15414a2c);
            canvas.drawCircle(random.nextInt(96), random.nextInt(96), .4f + random.nextFloat(), paint);
        }
        try (InputStream in = c.getAssets().open("ic_launcher.png")) { mascot = BitmapFactory.decodeStream(in); }
        Bitmap portrait = null;
        try (InputStream in = c.getAssets().open("tony_triceps.jpg")) { portrait = BitmapFactory.decodeStream(in); }
        catch (IOException ignored) { /* Keep the notebook usable if the optional portrait is missing. */ }
        tony = portrait != null ? portrait : mascot;
    }

    int dp(float n) { return Math.round(n * c.getResources().getDisplayMetrics().density); }

    Drawable paper() {
        BitmapDrawable tile = new BitmapDrawable(c.getResources(), grain);
        tile.setTileModeXY(Shader.TileMode.REPEAT, Shader.TileMode.REPEAT);
        return tile;
    }

    GradientDrawable shape(int color, int border, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(radius));
        if (border != 0) shape.setStroke(dp(1), border);
        return shape;
    }

    TextView label(String text, int sp, int color, boolean bold) {
        TextView v = new TextView(c);
        v.setText(text);
        v.setTextColor(color);
        v.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        v.setTypeface(Typeface.create(bold ? "sans-serif-medium" : "sans-serif", Typeface.NORMAL));
        v.setIncludeFontPadding(false);
        v.setLineSpacing(dp(2), 1);
        return v;
    }

    LinearLayout header(String title, String subtitle) {
        LinearLayout row = new LinearLayout(c);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout type = new LinearLayout(c);
        type.setOrientation(LinearLayout.VERTICAL);
        TextView name = label(title, 32, INK, true);
        name.setTypeface(Typeface.create("serif", Typeface.BOLD));
        name.setAccessibilityHeading(true);
        type.addView(name);
        TextView detail = label(subtitle, 14, MUTED, false);
        detail.setPadding(0, dp(6), dp(8), 0);
        type.addView(detail);
        row.addView(type, new LinearLayout.LayoutParams(0, -2, 1));
        ImageView mark = new ImageView(c);
        mark.setImageBitmap(mascot);
        mark.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        mark.setBackground(shape(PARCHMENT, 0, 12));
        mark.setClipToOutline(true);
        row.addView(mark, new LinearLayout.LayoutParams(dp(66), dp(66)));
        row.setPadding(0, dp(8), 0, dp(17));
        LinearLayout header = new LinearLayout(c);
        header.setOrientation(LinearLayout.VERTICAL);
        header.addView(row);
        View landscape = new View(c) {
            final Paint ink = new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(Canvas canvas) {
                float w = getWidth(), h = getHeight();
                ink.setColor(0x66e2aa2d);
                canvas.drawCircle(.76f*w, .34f*h, .23f*h, ink);
                for (int i = 0; i < 2; i++) {
                    float y = h * (.65f + .21f*i);
                    Path hill = new Path();
                    hill.moveTo(0, y);
                    hill.cubicTo(.2f*w, y-h*.65f, .30f*w, y+h*.38f, .51f*w, y-h*.15f);
                    hill.cubicTo(.76f*w, y-h*.72f, .84f*w, y+h*.12f, w, y-h*.22f);
                    hill.lineTo(w,h); hill.lineTo(0,h); hill.close();
                    ink.setColor(i == 0 ? 0x4484906a : 0x55414a2c);
                    canvas.drawPath(hill,ink);
                }
            }
        };
        landscape.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        header.addView(landscape, new LinearLayout.LayoutParams(-1,dp(23)));
        return header;
    }

    LinearLayout assistantIdentity(boolean compact) {
        LinearLayout row = new LinearLayout(c);
        row.setGravity(Gravity.CENTER_VERTICAL);
        int size = compact ? 36 : 56;
        ImageView avatar = new ImageView(c);
        avatar.setImageBitmap(tony);
        avatar.setScaleType(ImageView.ScaleType.CENTER_CROP);
        avatar.setBackground(shape(PARCHMENT, 0, size / 2));
        avatar.setClipToOutline(true);
        // The visible name identifies Tony; don't announce the decorative picture twice.
        avatar.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        row.addView(avatar, new LinearLayout.LayoutParams(dp(size), dp(size)));
        LinearLayout labels = new LinearLayout(c);
        labels.setOrientation(LinearLayout.VERTICAL);
        labels.setPadding(dp(10), 0, 0, 0);
        labels.addView(label("Tony Triceps", compact ? 15 : 19, INK, true));
        if (!compact) {
            labels.addView(label("Experimental AI · On-device recipe assistant", 14, MUTED, false));
        }
        row.addView(labels, new LinearLayout.LayoutParams(0, -2, 1));
        return row;
    }

    void rule(LinearLayout parent) {
        View v = new View(c);
        v.setBackgroundColor(LINE);
        parent.addView(v, new LinearLayout.LayoutParams(-1, dp(1)));
    }

    Button action(String label, boolean primary, View.OnClickListener listener) {
        Button b = new Button(c);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(15);
        b.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        b.setMinHeight(dp(48));
        b.setMinimumHeight(dp(48));
        b.setPadding(dp(14), dp(8), dp(14), dp(8));
        b.setStateListAnimator(null);
        b.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled}, new int[]{}},
                new int[]{MUTED, primary ? INK : OLIVE}));
        StateListDrawable states = new StateListDrawable();
        states.addState(new int[]{-android.R.attr.state_enabled}, shape(PARCHMENT, LINE, 6));
        states.addState(new int[]{android.R.attr.state_focused}, shape(primary ? GOLD : PAPER, OLIVE, 6));
        states.addState(new int[]{}, shape(primary ? GOLD : PAPER, primary ? 0 : LINE, 6));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x22414a2c), states, null));
        b.setOnClickListener(listener);
        return b;
    }

    void place(LinearLayout parent, View v, int gap) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = dp(gap);
        parent.addView(v, params);
    }
}
