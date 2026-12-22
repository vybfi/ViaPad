package dev.viapad;
import android.app.Activity;
import android.graphics.*;
import android.graphics.drawable.*;
import android.util.StateSet;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.lang.reflect.*;
/**
 * Low-contrast tablet navigation strip mounted into the Rail.
 *
 * <p>The four native toolbar icons are copied and re-tinted in the rail's soft slate family
 * (never the native white foreground, which disappears on a light surface); clicks are
 * forwarded to the real native ImageViews. The address entry is a small rounded search
 * pill with a weak grey-blue wash and ripple feedback. Everything is drawn with framework
 * types only so the same source runs under the plain-JVM smoke harness.</p>
 */
final class CompactNav {
    private static final String BROWSER = "mark.via.browser.d";
    private final Activity a;
    private final Rail rail;
    private Object fragment;
    private ViewGroup toolbar, nativeBar;
    private View colorSource;
    private TextView nativeAddress, entry;
    private final View[] sources = new View[4];
    private LinearLayout nav;
    private int savedHeight = Integer.MIN_VALUE, lastWidth = -1;
    private boolean mounted, expanded;
    /** True once the rail hid the toolbar for this mount; survives native height resets. */
    private boolean hidToolbar;
    CompactNav(Activity a, Rail rail) { this.a = a; this.rail = rail; }

    void sync(Object f) {
        if (f == null || !isBrowser(f) || !visible(f)) return;
        if (fragment != f) { if (mounted) restore(); else clear(); fragment = f; }
        if (!bind(f)) { if (mounted) restore(); else clear(); return; }
        // Fixed light family: never let a dark native toolbar turn the rail black.
        rail.matchToolbar(colorSource);
        if (intField(fragment, "X0") != 0 || !contains(toolbar, nativeBar)
                || colorSource.getHeight() != 0 || (!mounted && !readyToHide())) {
            if (mounted) restore(); else clear(); return;
        }
        if (!mounted) { build(); collapseToolbar(); mounted = true; }
        else if (lastWidth != rail.widthPx()) rebuild();
        else if (!expanded && hidToolbar && toolbarHeight() > 0) {
            // Native reset the bar height (e.g. returning from settings): collapse again so
            // the horizontal bar does not flash back in default mode.
            collapseToolbar();
        }
    }

    void restore() {
        if (toolbar != null && savedHeight != Integer.MIN_VALUE) {
            ViewGroup.LayoutParams lp = toolbar.getLayoutParams();
            if (lp != null) { lp.height = savedHeight; toolbar.setLayoutParams(lp); }
        }
        rail.setNavigation(null);
        nav = null; entry = null; toolbar = null; nativeBar = null; colorSource = null; nativeAddress = null;
        savedHeight = Integer.MIN_VALUE; lastWidth = -1; mounted = expanded = hidToolbar = false;
        clear();
    }

    private void clear() {
        fragment = null;
        for (int i = 0; i < sources.length; i++) sources[i] = null;
    }

    private boolean bind(Object f) {
        Object a0 = field(f, "A0"), x0 = field(f, "x0");
        if (mounted && (toolbar != a0 || nativeBar != x0)) { restore(); clear(); fragment = f; }
        Object y0 = field(fragment, "y0"), z0 = field(fragment, "z0");
        nativeAddress = (TextView) field(z0, "n");
        if (!(a0 instanceof ViewGroup) || !(x0 instanceof ViewGroup)
                || !(y0 instanceof View) || nativeAddress == null) return false;
        toolbar = (ViewGroup) a0; nativeBar = (ViewGroup) x0; colorSource = (View) y0;
        String[] names = {"r", "s", "t", "v"};
        int[] positions = {1, 2, 3, 5};
        for (int i = 0; i < 4; i++) {
            sources[i] = resolveIcon(nativeBar, positions[i], names[i]);
            if (sources[i] == null) return false;
        }
        return true;
    }

    private void build() {
        final boolean wide = wide();
        nav = new LinearLayout(a);
        nav.setOrientation(LinearLayout.VERTICAL);
        LinearLayout icons = new LinearLayout(a);
        icons.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        icons.setGravity(Gravity.CENTER);
        icons.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        for (View source : sources) icons.addView(icon((ImageView) source, wide));

        entry = new TextView(a);
        entry.setText(label());
        entry.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        entry.setSingleLine(true);
        entry.setGravity(Gravity.CENTER);
        entry.setIncludeFontPadding(false);
        entry.setTextColor(SoftTheme.TEXT);
        entry.setClickable(true); entry.setFocusable(true);
        entry.setContentDescription("地址与搜索");
        entry.setBackground(entryBackground());
        entry.setPadding(dp(6), 0, dp(6), 0);
        LinearLayout.LayoutParams entryLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(36));
        int inset = dp(SoftTheme.ENTRY_INSET_DP);
        entryLp.leftMargin = inset; entryLp.rightMargin = inset; entryLp.bottomMargin = dp(6);
        entry.setLayoutParams(entryLp);
        entry.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { toggleAddress(); }
        });

        nav.addView(icons);
        nav.addView(entry);
        rail.setNavigation(nav);
        lastWidth = rail.widthPx();
    }

    /** Soft grey-blue rounded pill with a pressed layer; state list keeps native ripple feel. */
    private Drawable entryBackground() {
        Drawable rest = rounded(SoftTheme.ENTRY_BG, SoftTheme.ENTRY_RADIUS_DP);
        Drawable pressed = rounded(SoftTheme.PRESSED_BG, SoftTheme.ENTRY_RADIUS_DP);
        StateListDrawable states = new StateListDrawable();
        states.addState(new int[]{android.R.attr.state_pressed}, pressed);
        states.addState(new int[]{android.R.attr.state_focused}, pressed);
        states.addState(StateSet.WILD_CARD, rest);
        return states;
    }

    private static GradientDrawable rounded(int color, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.RECTANGLE);
        g.setColor(color);
        g.setCornerRadius(radiusDp);
        return g;
    }

    private void rebuild() {
        rail.setNavigation(null); nav = null; entry = null; build();
        if (expanded) expandToolbar(); else collapseToolbar();
    }

    private View icon(final ImageView source, boolean wide) {
        ImageView b = new ImageView(a);
        Drawable d = source.getDrawable(), copy = copyOf(d);
        if (copy != null) {
            // Always replace the native foreground tint with our own slate; the source
            // drawable keeps its original filter untouched.
            copy.setColorFilter(SoftTheme.ICON_TINT, PorterDuff.Mode.SRC_IN);
            b.setImageDrawable(copy);
        }
        b.setContentDescription(source.getContentDescription());
        b.setBackground(iconBackground());
        b.setPadding(dp(10), dp(10), dp(10), dp(10));
        b.setScaleType(ImageView.ScaleType.FIT_CENTER);
        b.setClickable(true); b.setFocusable(true);
        b.setLayoutParams(wide ? new LinearLayout.LayoutParams(0, dp(40), 1f)
                : new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)));
        b.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { source.performClick(); }
        });
        return b;
    }

    /** Circular-friendly faint wash used only while an icon is pressed or focused. */
    private Drawable iconBackground() {
        Drawable pressed = rounded(SoftTheme.PRESSED_BG, 10);
        StateListDrawable states = new StateListDrawable();
        states.addState(new int[]{android.R.attr.state_pressed}, pressed);
        states.addState(new int[]{android.R.attr.state_focused}, rounded(SoftTheme.SURFACE_ALT, 10));
        states.addState(StateSet.WILD_CARD, new ColorDrawable(0x00000000));
        return states;
    }

    private static Drawable copyOf(Drawable d) {
        if (d == null) return null;
        Drawable.ConstantState cs = d.getConstantState();
        if (cs != null) {
            Drawable copy = cs.newDrawable().mutate();
            if (copy != null) return copy;
        }
        Rect old = new Rect(d.getBounds());
        Bitmap bm = Bitmap.createBitmap(Math.max(1, d.getIntrinsicWidth()),
                Math.max(1, d.getIntrinsicHeight()), Bitmap.Config.ARGB_8888);
        d.setBounds(0, 0, bm.getWidth(), bm.getHeight()); d.draw(new Canvas(bm)); d.setBounds(old);
        BitmapDrawable copy = new BitmapDrawable(bm); copy.setBounds(old); return copy;
    }

    private void toggleAddress() {
        if (!expanded) { expandToolbar(); nativeAddress.performClick(); }
        else collapseToolbar();
    }

    private int toolbarHeight() {
        if (toolbar == null) return 0;
        int h = toolbar.getHeight();
        if (h > 0) return h;
        ViewGroup.LayoutParams lp = toolbar.getLayoutParams();
        return lp == null ? 0 : lp.height;
    }

    private void collapseToolbar() {
        if (savedHeight == Integer.MIN_VALUE) {
            ViewGroup.LayoutParams lp = toolbar.getLayoutParams();
            if (lp == null) return;
            savedHeight = lp.height;
        }
        ViewGroup.LayoutParams lp = toolbar.getLayoutParams();
        if (lp != null) { lp.height = 0; toolbar.setLayoutParams(lp); }
        expanded = false;
        hidToolbar = true;
        applyEntryLook();
    }

    private void expandToolbar() {
        ViewGroup.LayoutParams lp = toolbar.getLayoutParams();
        if (lp != null && savedHeight != Integer.MIN_VALUE) {
            lp.height = savedHeight; toolbar.setLayoutParams(lp);
        }
        expanded = true;
        applyEntryLook();
    }

    private void applyEntryLook() {
        if (entry == null) return;
        entry.setText(expanded ? "收起" : label());
        entry.setTextColor(expanded ? SoftTheme.SELECTED_TEXT : SoftTheme.TEXT);
    }

    private boolean wide() { return rail.widthPx() >= dp(128); }
    private String label() { return wide() ? "地址 / 搜索" : "地址"; }

    /** Usable whether the toolbar has been laid out yet or only carries its saved height. */
    private boolean readyToHide() {
        return toolbar.getLayoutParams() != null && toolbarHeight() > 0;
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP,
                v, a.getResources().getDisplayMetrics()));
    }

    private static View resolveIcon(ViewGroup bar, int position, String idName) {
        int id = staticId(idName);
        View v = id != 0 ? bar.findViewById(id) : null;
        if (!(v instanceof ImageView) && position < bar.getChildCount()) v = bar.getChildAt(position);
        return v instanceof ImageView && ((ImageView) v).getDrawable() != null ? v : null;
    }

    private static int staticId(String name) {
        for (String cls : new String[]{"aw", "defpackage.aw"}) {
            try {
                Field f = Class.forName(cls).getDeclaredField(name);
                f.setAccessible(true); return f.getInt(null);
            } catch (Throwable ignored) { }
        }
        return 0;
    }

    private static boolean contains(ViewGroup p, View child) {
        for (int i = 0; i < p.getChildCount(); i++) {
            View v = p.getChildAt(i);
            if (v == child || (v instanceof ViewGroup && contains((ViewGroup) v, child))) return true;
        }
        return false;
    }

    private static boolean isBrowser(Object f) {
        String n = f.getClass().getName();
        return BROWSER.equals(n) || n.startsWith(BROWSER + "$");
    }

    private static boolean visible(Object f) {
        Object o = invoke(f, "o1");
        View v = (View) field(f, "T");
        return Boolean.TRUE.equals(o) && v != null && v.getVisibility() == View.VISIBLE;
    }

    private static int intField(Object t, String name) {
        Object v = field(t, name);
        return v instanceof Integer ? ((Integer) v).intValue() : -1;
    }

    private static Object invoke(Object t, String name) {
        for (Class<?> c = t.getClass(); c != null; c = c.getSuperclass()) {
            try {
                Method m = c.getDeclaredMethod(name); m.setAccessible(true); return m.invoke(t);
            } catch (NoSuchMethodException e) { } catch (Throwable ignored) { return null; }
        }
        return null;
    }

    private static Object field(Object t, String name) {
        for (Class<?> c = t.getClass(); c != null; c = c.getSuperclass()) {
            try {
                Field f = c.getDeclaredField(name); f.setAccessible(true); return f.get(t);
            } catch (NoSuchFieldException e) { } catch (Throwable ignored) { return null; }
        }
        return null;
    }
}
