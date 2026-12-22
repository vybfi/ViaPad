# -*- coding: utf-8 -*-
"""Offline JVM interaction test for ViaPad's production CompactNav.

Reuses host_smoke.STUBS and overrides only the native View / Rail / browser
fragment stubs needed for navigation interaction checks. Production source
compiled straight from disk (never copied or edited):
  ViaPad/src/dev/viapad/CompactNav.java

Until that file exists, this script reports WAITING_FOR_COMPACTNAV and does
not compile or touch the device. Run:  python ViaPad/qa/nav_smoke.py [--keep]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import host_smoke  # noqa: E402

PROD = HERE.parent / "src" / "dev" / "viapad"
COMPACT_NAV = PROD / "CompactNav.java"

STUBS = dict(host_smoke.STUBS)

# Production CompactNav replaces the recording stub used by host_smoke.
STUBS.pop("dev/viapad/CompactNav.java", None)

STUBS["android/R.java"] = """
package android;
public final class R {
    public static final class id {
        public static final int content = 0x01020002;
    }
    public static final class attr {
        public static final int selectableItemBackground = 0x01030006;
        public static final int state_pressed = 0x010100a7;
        public static final int state_focused = 0x0101009c;
    }
}
"""

# State-list drawables used by SoftTheme-driven pressed feedback in CompactNav.
STUBS["android/graphics/drawable/StateListDrawable.java"] = """
package android.graphics.drawable;
import java.util.ArrayList;
import java.util.List;
public class StateListDrawable extends Drawable {
    public static final class Entry {
        public final int[] states;
        public final Drawable drawable;
        Entry(int[] states, Drawable drawable) { this.states = states; this.drawable = drawable; }
    }
    public final List<Entry> entries = new ArrayList<Entry>();
    public void addState(int[] states, Drawable drawable) { entries.add(new Entry(states, drawable)); }
    /** Test helper: resolve the first entry matching the given pressed/focused flags. */
    public Drawable current(boolean pressed, boolean focused) {
        for (Entry e : entries) {
            if (e.states == null || e.states.length == 0) return e.drawable;
            boolean ok = true;
            for (int st : e.states) {
                if (st == android.R.attr.state_pressed && !pressed) ok = false;
                else if (st == android.R.attr.state_focused && !focused) ok = false;
            }
            if (ok) return e.drawable;
        }
        return null;
    }
}
"""

# ------------------------------------------------------------------
# Production CompactNav dependencies: graphics, TypedValue, native IDs
# ------------------------------------------------------------------
STUBS["android/util/StateSet.java"] = """
package android.util;
public final class StateSet {
    public static final int[] WILD_CARD = new int[0];
}
"""

STUBS["android/util/TypedValue.java"] = """
package android.util;
import android.content.res.DisplayMetrics;
public class TypedValue {
    public static final int COMPLEX_UNIT_PX = 0;
    public static final int COMPLEX_UNIT_DIP = 1;
    public static final int COMPLEX_UNIT_SP = 2;
    public int resourceId;
    public static float applyDimension(int unit, float value, DisplayMetrics metrics) {
        if (metrics == null) return value;
        switch (unit) {
            case COMPLEX_UNIT_DIP: return value * metrics.density;
            case COMPLEX_UNIT_SP: return value * metrics.scaledDensity;
            default: return value;
        }
    }
}
"""

STUBS["android/view/Gravity.java"] = """
package android.view;
public final class Gravity {
    public static final int TOP = 0x30;
    public static final int BOTTOM = 0x50;
    public static final int LEFT = 0x03;
    public static final int RIGHT = 0x05;
    public static final int START = 0x00800003;
    public static final int END = 0x00800005;
    public static final int CENTER_VERTICAL = 0x10;
    public static final int CENTER_HORIZONTAL = 0x01;
    public static final int CENTER = 0x11;
    public static final int FILL = 0x77;
}
"""

STUBS["android/graphics/ColorFilter.java"] = """
package android.graphics;
public class ColorFilter {}
"""

STUBS["android/graphics/PorterDuff.java"] = """
package android.graphics;
public final class PorterDuff {
    public enum Mode { SRC_IN, SRC_ATOP, MUL, ADD }
}
"""

STUBS["android/graphics/PorterDuffColorFilter.java"] = """
package android.graphics;
public class PorterDuffColorFilter extends ColorFilter {
    public final int color;
    public final PorterDuff.Mode mode;
    public PorterDuffColorFilter(int color, PorterDuff.Mode mode) {
        this.color = color; this.mode = mode;
    }
}
"""

STUBS["android/graphics/Bitmap.java"] = """
package android.graphics;
public class Bitmap {
    public final int width, height;
    public boolean recycled;
    public Bitmap(int width, int height) { this.width = width; this.height = height; }
    public int getWidth() { return width; }
    public int getHeight() { return height; }
    public static Bitmap createBitmap(int width, int height, Bitmap.Config config) {
        return new Bitmap(width, height);
    }
    public boolean isRecycled() { return recycled; }
    public void recycle() { recycled = true; }
    public enum Config { ARGB_8888, RGB_565, ALPHA_8 }
}
"""

STUBS["android/graphics/Paint.java"] = """
package android.graphics;
public class Paint {
    public int color;
    public ColorFilter colorFilter;
    public void setColor(int c) { color = c; }
    public void setColorFilter(ColorFilter f) { colorFilter = f; }
    public ColorFilter getColorFilter() { return colorFilter; }
}
"""

STUBS["android/graphics/Canvas.java"] = """
package android.graphics;
public class Canvas {
    public final Bitmap bitmap;
    public int drawBitmapCalls;
    public Canvas(Bitmap bitmap) { this.bitmap = bitmap; }
    public void drawBitmap(Bitmap b, float left, float top, Paint paint) { drawBitmapCalls++; }
    public void drawColor(int color) {}
    public void drawRect(Rect r, Paint paint) {}
}
"""

STUBS["android/graphics/Rect.java"] = """
package android.graphics;
public class Rect {
    public int left, top, right, bottom;
    public Rect() {}
    public Rect(int l, int t, int r, int b) { left = l; top = t; right = r; bottom = b; }
    public Rect(Rect other) { set(other); }
    public void set(int l, int t, int r, int b) { left = l; top = t; right = r; bottom = b; }
    public void set(Rect other) { set(other.left, other.top, other.right, other.bottom); }
}
"""

STUBS["android/graphics/Color.java"] = """
package android.graphics;
public final class Color {
    public static int parseColor(String s) { return 0; }
    public static int argb(int a, int r, int g, int b) { return (a << 24) | (r << 16) | (g << 8) | b; }
    public static int rgb(int r, int g, int b) { return argb(255, r, g, b); }
}
"""

STUBS["android/graphics/drawable/Drawable.java"] = """
package android.graphics.drawable;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffColorFilter;
import android.graphics.Rect;
public class Drawable {
    public boolean mutated;
    public ColorFilter colorFilter;
    public int alpha = 255;
    public final Rect bounds = new Rect();
    public ConstantState getConstantState() { return new ConstantState(this); }
    public Drawable mutate() { mutated = true; return this; }
    public void setColorFilter(ColorFilter f) { colorFilter = f; }
    public void setColorFilter(int color, PorterDuff.Mode mode) {
        colorFilter = new PorterDuffColorFilter(color, mode);
    }
    public ColorFilter getColorFilter() { return colorFilter; }
    public void setAlpha(int a) { alpha = a; }
    public void setBounds(int l, int t, int r, int b) { bounds.set(l, t, r, b); }
    public void setBounds(Rect r) { bounds.set(r); }
    public Rect getBounds() { return bounds; }
    public int getIntrinsicWidth() { return 40; }
    public int getIntrinsicHeight() { return 40; }
    public void draw(Canvas canvas) {}
    public static class ConstantState {
        private final Drawable source;
        public ConstantState(Drawable source) { this.source = source; }
        public Drawable newDrawable() {
            Drawable copy = new Drawable();
            copy.colorFilter = source.colorFilter;
            copy.alpha = source.alpha;
            return copy;
        }
    }
}
"""

STUBS["android/graphics/drawable/ColorDrawable.java"] = """
package android.graphics.drawable;
public class ColorDrawable extends Drawable {
    public int color;
    public ColorDrawable(int color) { this.color = color; }
    public ConstantState getConstantState() { return new ConstantState(this); }
    public static class ConstantState extends Drawable.ConstantState {
        private final int color;
        public ConstantState(ColorDrawable d) { super(d); color = d.color; }
        public Drawable newDrawable() { return new ColorDrawable(color); }
    }
}
"""

STUBS["android/graphics/drawable/GradientDrawable.java"] = """
package android.graphics.drawable;
public class GradientDrawable extends Drawable {
    public int color;
    public int shape = -1;
    public float cornerRadius = 0f;
    public static final int RECTANGLE = 0;
    public static final int OVAL = 1;
    public void setShape(int s) { shape = s; }
    public void setColor(int c) { color = c; }
    public void setCornerRadius(float r) { cornerRadius = r; }
    public void setStroke(int width, int color) {}
}
"""

STUBS["android/graphics/drawable/BitmapDrawable.java"] = """
package android.graphics.drawable;
import android.graphics.Bitmap;
public class BitmapDrawable extends Drawable {
    public final Bitmap bitmap;
    public BitmapDrawable(Bitmap bitmap) { this.bitmap = bitmap; }
    public Bitmap getBitmap() { return bitmap; }
    public int getIntrinsicWidth() { return bitmap == null ? 0 : bitmap.getWidth(); }
    public int getIntrinsicHeight() { return bitmap == null ? 0 : bitmap.getHeight(); }
}
"""

STUBS["android/content/res/ColorStateList.java"] = """
package android.content.res;
public class ColorStateList {
    public static ColorStateList valueOf(int[][] states, int[] colors) { return new ColorStateList(); }
}
"""

STUBS["defpackage/aw.java"] = """
package defpackage;
/** Native toolbar icon IDs used by CompactNav.resolveIcon. */
public final class aw {
    public static final int r = 101;
    public static final int s = 102;
    public static final int t = 103;
    public static final int v = 104;
}
"""

# ------------------------------------------------------------------
# Overrides: richer native View / ViewGroup / widget stubs, real click
# dispatch, simulated Rail public API and a browser fragment view tree.
# ------------------------------------------------------------------
STUBS["android/content/SharedPreferences.java"] = """
package android.content;
public class SharedPreferences {
    public boolean getBoolean(String key, boolean def) { return def; }
    public int getInt(String key, int def) { return def; }
    public String getString(String key, String def) { return def; }
    public boolean contains(String key) { return false; }
    public Editor edit() { return new Editor(); }
    public static class Editor {
        public Editor putBoolean(String key, boolean value) { return this; }
        public Editor putInt(String key, int value) { return this; }
        public Editor apply() { return this; }
        public boolean commit() { return true; }
    }
}
"""

STUBS["android/content/res/Configuration.java"] = """
package android.content.res;
public class Configuration {
    public int orientation = 1;
    public float fontScale = 1.0f;
}
"""

STUBS["android/content/res/DisplayMetrics.java"] = """
package android.content.res;
public class DisplayMetrics {
    public float density = 1.0f;
    public float scaledDensity = 1.0f;
    public int widthPixels = 2560;
    public int heightPixels = 1600;
}
"""

STUBS["android/content/res/Resources.java"] = """
package android.content.res;
public class Resources {
    public final Theme theme = new Theme();
    public Theme getTheme() { return theme; }
    public final DisplayMetrics getDisplayMetrics() { return new DisplayMetrics(); }
    public Configuration getConfiguration() { return new Configuration(); }
    public int getDimensionPixelSize(int id) { return 0; }
    public int getColor(int id) { return 0; }
    public String getString(int id) { return ""; }
    public static class Theme {
        public boolean resolveAttribute(int attr, android.util.TypedValue out, boolean resolveRefs) {
            if (out != null) out.resourceId = attr;
            return true;
        }
    }
}
"""

STUBS["android/content/Context.java"] = """
package android.content;
import android.content.res.Resources;
public class Context {
    public static final int MODE_PRIVATE = 0;
    public Context getApplicationContext() { return this; }
    public Resources getResources() { return new Resources(); }
    public SharedPreferences getSharedPreferences(String name, int mode) { return new SharedPreferences(); }
    public void sendBroadcast(android.content.Intent intent) {}
}
"""

STUBS["android/content/Intent.java"] = """
package android.content;
public class Intent {
    public Intent() {}
    public Intent(String action) {}
    public Intent putExtra(String k, String v) { return this; }
}
"""

STUBS["android/app/Activity.java"] = """
package android.app;
import android.content.Context;
public class Activity extends Context {
    public final Application app = new Application();
    public android.view.ViewGroup contentView;
    public boolean finishing;
    public boolean destroyed;
    public Application getApplication() { return app; }
    public <T extends android.view.View> T findViewById(int id) {
        if (id == android.R.id.content && contentView != null) {
            @SuppressWarnings("unchecked") T result = (T) contentView;
            return result;
        }
        return null;
    }
    public boolean isFinishing() { return finishing; }
    public boolean isDestroyed() { return destroyed; }
    public void finish() { finishing = true; }
    public void runOnUiThread(Runnable r) { if (r != null) r.run(); }
    public android.content.res.Resources.Theme getTheme() { return getResources().getTheme(); }
}
"""

STUBS["android/view/View.java"] = """
package android.view;
import android.content.Context;
import java.util.ArrayList;
import java.util.List;
public class View {
    public static final int VISIBLE = 0;
    public static final int INVISIBLE = 4;
    public static final int GONE = 8;
    public interface OnClickListener { void onClick(View v); }
    public interface OnLongClickListener { boolean onLongClick(View v); }
    public static final class MeasureSpec {
        public static final int UNSPECIFIED = 0;
        public static final int EXACTLY = 0x40000000;
        public static final int AT_MOST = -2147483648;
        public static int makeMeasureSpec(int size, int mode) { return size; }
        public static int getSize(int spec) { return spec < 0 ? 0 : spec; }
        public static int getMode(int spec) { return spec < 0 ? AT_MOST : EXACTLY; }
    }
    private int visibility = VISIBLE;
    private int id = -1;
    private int width, height, measuredWidth, measuredHeight;
    private int minWidth, minHeight;
    private int paddingLeft, paddingTop, paddingRight, paddingBottom;
    private float alpha = 1.0f;
    private boolean clickable, enabled = true, selected, focusable, clipToPadding = true, saveEnabled = true;
    private Object tag, background;
    private CharSequence contentDescription;
    private OnClickListener clickListener;
    private OnLongClickListener longClickListener;
    public final List<Runnable> posted = new ArrayList<Runnable>();
    ViewParent mParent;
    private ViewGroup.LayoutParams mLayoutParams;
    private OnApplyWindowInsetsListener insetsListener;
    public View() {}
    public View(Context c) {}
    public int getId() { return id; }
    public void setId(int v) { id = v; }
    public void setVisibility(int v) { visibility = v; }
    public int getVisibility() { return visibility; }
    public boolean isShown() { return visibility == VISIBLE; }
    public ViewParent getParent() { return mParent; }
    public ViewGroup.LayoutParams getLayoutParams() { return mLayoutParams; }
    public void setLayoutParams(ViewGroup.LayoutParams lp) {
        mLayoutParams = lp;
        if (lp != null && lp.height >= 0) height = lp.height;
    }
    public void setPadding(int l, int t, int r, int b) {
        paddingLeft = l; paddingTop = t; paddingRight = r; paddingBottom = b;
    }
    public int getPaddingLeft() { return paddingLeft; }
    public int getPaddingTop() { return paddingTop; }
    public int getPaddingRight() { return paddingRight; }
    public int getPaddingBottom() { return paddingBottom; }
    public void setMinimumWidth(int v) { minWidth = v; }
    public int getMinimumWidth() { return minWidth; }
    public void setMinimumHeight(int v) { minHeight = v; }
    public int getMinimumHeight() { return minHeight; }
    public int getWidth() { return width; }
    public int getHeight() { return height; }
    public int getMeasuredWidth() { return measuredWidth; }
    public int getMeasuredHeight() { return measuredHeight; }
    public void measure(int wSpec, int hSpec) {
        measuredWidth = MeasureSpec.getSize(wSpec);
        measuredHeight = MeasureSpec.getSize(hSpec);
    }
    public void layout(int l, int t, int r, int b) { width = r - l; height = b - t; }
    public float getAlpha() { return alpha; }
    public void setAlpha(float a) { alpha = a; }
    public void setClickable(boolean v) { clickable = v; }
    public boolean isClickable() { return clickable; }
    public void setEnabled(boolean v) { enabled = v; }
    public boolean isEnabled() { return enabled; }
    public void setSelected(boolean v) { selected = v; }
    public boolean isSelected() { return selected; }
    public void setFocusable(boolean v) { focusable = v; }
    public boolean isFocusable() { return focusable; }
    public void setClipToPadding(boolean v) { clipToPadding = v; }
    public boolean getClipToPadding() { return clipToPadding; }
    public void setSaveEnabled(boolean v) { saveEnabled = v; }
    public boolean getSaveEnabled() { return saveEnabled; }
    public void setBackground(Object d) { background = d; }
    public Object getBackground() { return background; }
    public void setBackgroundResource(int resId) { background = Integer.valueOf(resId); }
    public void setWidth(int w) { width = w; }
    public void setHeight(int h) { height = h; }
    public void setTag(Object o) { tag = o; }
    public Object getTag() { return tag; }
    public void setTag(int k, Object o) { tag = o; }
    public Object getTag(int k) { return tag; }
    public void setContentDescription(CharSequence s) { contentDescription = s; }
    public CharSequence getContentDescription() { return contentDescription; }
    public void setOnClickListener(OnClickListener l) { clickListener = l; clickable = l != null; }
    public void setOnLongClickListener(OnLongClickListener l) { longClickListener = l; }
    /** Stub-only helper: dispatch a real click through the stored listener. */
    public boolean performClick() {
        if (clickListener == null || !enabled) return false;
        clickListener.onClick(this);
        return true;
    }
    public boolean performLongClick() {
        return longClickListener != null && longClickListener.onLongClick(this);
    }
    public boolean post(Runnable r) { if (r != null) posted.add(r); return true; }
    public void removeCallbacks(Runnable r) { posted.remove(r); }
    public View findViewById(int id) { return id == this.id ? this : null; }
    public void setOnApplyWindowInsetsListener(OnApplyWindowInsetsListener l) { insetsListener = l; }
    public WindowInsets callApplyWindowInsets(WindowInsets in) {
        return insetsListener == null ? in : insetsListener.onApplyWindowInsets(this, in);
    }
    public interface OnApplyWindowInsetsListener {
        WindowInsets onApplyWindowInsets(View v, WindowInsets insets);
    }
}
"""

STUBS["android/view/ViewGroup.java"] = """
package android.view;
import android.content.Context;
import java.util.ArrayList;
import java.util.List;
public class ViewGroup extends View implements ViewParent {
    public static class LayoutParams {
        public static final int MATCH_PARENT = -1;
        public static final int FILL_PARENT = -1;
        public static final int WRAP_CONTENT = -2;
        public int width, height;
        public LayoutParams(int w, int h) { width = w; height = h; }
        public LayoutParams(LayoutParams source) { this(source.width, source.height); }
    }
    public static class MarginLayoutParams extends LayoutParams {
        public int leftMargin, rightMargin, topMargin, bottomMargin;
        public MarginLayoutParams(int w, int h) { super(w, h); }
        public MarginLayoutParams(LayoutParams source) { super(source); }
    }
    private final List<View> children = new ArrayList<View>();
    public ViewGroup() {}
    public ViewGroup(Context c) { super(c); }
    public void addView(View child) { addView(child, -1, null); }
    public void addView(View child, LayoutParams params) { addView(child, -1, params); }
    public void addView(View child, int index, LayoutParams params) {
        if (child == null) throw new IllegalArgumentException("child == null");
        if (child.getParent() instanceof ViewGroup) ((ViewGroup) child.getParent()).removeView(child);
        if (params == null) params = child.getLayoutParams();
        if (params == null) params = new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT);
        child.setLayoutParams(params);
        child.mParent = this;
        if (index < 0 || index > children.size()) children.add(child);
        else children.add(index, child);
    }
    public void removeView(View child) {
        children.remove(child);
        if (child != null && child.getParent() == this) child.mParent = null;
    }
    public void removeAllViews() {
        for (View child : children) if (child != null && child.getParent() == this) child.mParent = null;
        children.clear();
    }
    public int indexOfChild(View child) { return children.indexOf(child); }
    public int getChildCount() { return children.size(); }
    public View getChildAt(int index) { return children.get(index); }
    public View findViewById(int id) {
        if (id == getId()) return this;
        for (View child : children) {
            View found = child.findViewById(id);
            if (found != null) return found;
        }
        return null;
    }
}
"""

STUBS["android/widget/FrameLayout.java"] = """
package android.widget;
import android.content.Context;
import android.view.ViewGroup;
public class FrameLayout extends ViewGroup {
    public static class LayoutParams extends ViewGroup.MarginLayoutParams {
        public int gravity = -1;
        public LayoutParams(int w, int h) { super(w, h); }
        public LayoutParams(ViewGroup.LayoutParams source) { super(source); }
    }
    public FrameLayout() { super(); }
    public FrameLayout(Context c) { super(c); }
}
"""

STUBS["android/widget/LinearLayout.java"] = """
package android.widget;
import android.content.Context;
import android.view.ViewGroup;
public class LinearLayout extends ViewGroup {
    public static final int HORIZONTAL = 0;
    public static final int VERTICAL = 1;
    public static class LayoutParams extends ViewGroup.MarginLayoutParams {
        public int gravity = -1;
        public float weight = 0.0f;
        public LayoutParams(int w, int h) { super(w, h); }
        public LayoutParams(ViewGroup.LayoutParams source) { super(source); }
        public LayoutParams(int w, int h, float weight) { super(w, h); this.weight = weight; }
    }
    private int orientation = HORIZONTAL;
    private int gravity = -1;
    public LinearLayout() { super(); }
    public LinearLayout(Context c) { super(c); }
    public void setOrientation(int o) { orientation = o; }
    public int getOrientation() { return orientation; }
    public void setGravity(int g) { gravity = g; }
    public int getGravity() { return gravity; }
}
"""

STUBS["android/widget/TextView.java"] = """
package android.widget;
import android.content.Context;
import android.view.View;
public class TextView extends View {
    private CharSequence text = "";
    private float textSize, letterSpacing;
    private boolean singleLine;
    private int gravity = -1;
    private int textColor = 0xff000000;
    public TextView() {}
    public TextView(Context c) { super(c); }
    public void setText(CharSequence s) { text = s == null ? "" : s; }
    public CharSequence getText() { return text; }
    public void setTextSize(int unit, float size) { textSize = size; }
    public float getTextSize() { return textSize; }
    public void setTextColor(int color) { textColor = color; }
    public int getCurrentTextColor() { return textColor; }
    public void setGravity(int g) { gravity = g; }
    public int getGravity() { return gravity; }
    public void setSingleLine(boolean v) { singleLine = v; }
    public boolean isSingleLine() { return singleLine; }
    public boolean includeFontPadding = true;
    public void setIncludeFontPadding(boolean v) { includeFontPadding = v; }
    public void setLetterSpacing(float v) { letterSpacing = v; }
    public float getLetterSpacing() { return letterSpacing; }
    public void setTypeface(Object tf) {}
    public void setCompoundDrawablesWithIntrinsicBounds(Object l, Object t, Object r, Object b) {}
}
"""

STUBS["android/widget/ImageView.java"] = """
package android.widget;
import android.content.Context;
import android.graphics.ColorFilter;
import android.graphics.drawable.Drawable;
import android.view.View;
public class ImageView extends View {
    public enum ScaleType { FIT_CENTER, CENTER, CENTER_CROP, FIT_XY, MATRIX }
    private Drawable drawable;
    private ScaleType scaleType;
    private int imageResource;
    public ImageView() {}
    public ImageView(Context c) { super(c); }
    public void setImageResource(int resId) {
        imageResource = resId;
        drawable = new Drawable();
    }
    public void setImageDrawable(Drawable d) { drawable = d; }
    public Drawable getDrawable() { return drawable; }
    public int getImageResource() { return imageResource; }
    public void setScaleType(ScaleType st) { scaleType = st; }
    public ScaleType getScaleType() { return scaleType; }
    public void setColorFilter(ColorFilter f) {
        if (drawable != null) drawable.setColorFilter(f);
    }
    public void setColorFilter(int color) {
        if (drawable != null) drawable.setColorFilter(new android.graphics.PorterDuffColorFilter(
                color, android.graphics.PorterDuff.Mode.SRC_IN));
    }
}
"""

STUBS["android/widget/ImageButton.java"] = """
package android.widget;
import android.content.Context;
public class ImageButton extends ImageView {
    public ImageButton() {}
    public ImageButton(Context c) { super(c); }
}
"""

STUBS["android/widget/Button.java"] = """
package android.widget;
import android.content.Context;
public class Button extends TextView {
    public Button() {}
    public Button(Context c) { super(c); }
}
"""

STUBS["android/widget/ProgressBar.java"] = """
package android.widget;
import android.content.Context;
import android.view.View;
public class ProgressBar extends View {
    public ProgressBar() {}
    public ProgressBar(Context c) { super(c); }
}
"""

STUBS["dev/viapad/Rail.java"] = """
package dev.viapad;
import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import java.util.ArrayList;
import java.util.List;
/** Simulated Rail exposing the production public API plus deterministic test hooks. */
public final class Rail extends LinearLayout {
    public interface Actions {
        void select(int index);
        void close(int index);
        void create();
        void resize(int widthPx);
    }
    public final Actions actions;
    public static final int EXPANDED = 196;
    public static final int COLLAPSED = 60;
    private int widthPx = EXPANDED;
    private boolean collapsed = false;
    private View navSlot;
    public int updateCount = 0;
    public int setNavigationCount = 0;
    public int matchToolbarCount = 0;
    public List<String> lastTitles = new ArrayList<String>();
    public int lastActive = -1;
    public Rail(Activity a, Actions actions) {
        super(a);
        this.actions = actions;
        setOrientation(VERTICAL);
        setMinimumWidth(widthPx);
    }
    public void setNavigation(View controls) {
        setNavigationCount++;
        if (controls != null && controls == navSlot) return;
        if (navSlot != null) removeView(navSlot);
        navSlot = null;
        if (controls == null) return;
        if (controls.getParent() instanceof ViewGroup) ((ViewGroup) controls.getParent()).removeView(controls);
        navSlot = controls;
        addView(controls, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    }
    public View navigationSlot() { return navSlot; }
    public void matchToolbar(View toolbar) { matchToolbarCount++; }
    public int widthPx() { return widthPx; }
    public void update(List<String> titles, int activeIndex) {
        updateCount++;
        lastTitles = titles == null ? new ArrayList<String>() : new ArrayList<String>(titles);
        lastActive = activeIndex;
    }
    /** Test hook: mimics the real header chevron toggling rail width. */
    public void setCollapsed(boolean value) {
        if (collapsed == value) return;
        collapsed = value;
        widthPx = collapsed ? COLLAPSED : EXPANDED;
        setMinimumWidth(widthPx);
        if (actions != null) actions.resize(widthPx);
    }
    public boolean isCollapsed() { return collapsed; }
}
"""

STUBS["mark/via/browser/d.java"] = """
package mark.via.browser;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
/** Simulated Via browser fragment with native toolbar and web view fields. */
public class d {
    public Object M0;
    public Object o0;
    public View T;
    public LinearLayout A0;
    public LinearLayout y0;
    public FrameLayout s0;
    public ViewGroup B0;
    public ImageView v0;
    public ProgressBar t0;
    public Object w0;
    public ViewGroup x0;
    public Z0 z0;
    public int X0;
    public boolean visibleFlag = true;
    public boolean o1() { return visibleFlag; }

    public static class Z0 {
        public TextView n;
    }

    public static class Tab {
        public String title;
        public String url;
        public Tab(String t, String u) { title = t; url = u; }
        public String getTitle() { return title; }
        public String getUrl() { return url; }
    }
    public static class Manager {
        public final List<Tab> tabs = new ArrayList<Tab>();
        public int activeIndex = 0;
        public List<Tab> c() { return tabs; }
        public int i() { return tabs.size(); }
        public int l() { return activeIndex; }
    }
    public static class Controller {
        public final List<String> calls = new ArrayList<String>();
        public final Manager manager;
        public Controller(Manager m) { manager = m; }
        public void g1(String url, boolean z) { calls.add("g1(" + url + "," + z + ")"); }
        public void U1(int index) { calls.add("U1(" + index + ")"); }
        public void A0(int index) { calls.add("A0(" + index + ")"); }
    }
}
"""

# Minimal baseline test; extended with real dispatch / layout assertions once
# production CompactNav.java is available.
TEST_JAVA = r"""
package dev.viapad;

import android.app.Activity;
import android.graphics.ColorFilter;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffColorFilter;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import defpackage.aw;
import mark.via.browser.d;

public class NavSmoke {
    static int passed = 0;
    static int failed = 0;
    static final List<String> CLICKS = new ArrayList<String>();

    static void check(boolean ok, String msg) {
        if (ok) { passed++; System.out.println("[PASS] " + msg); }
        else { failed++; System.out.println("[FAIL] " + msg); }
    }
    static void eqInt(int expect, int actual, String msg) {
        check(expect == actual, msg + " (expect=" + expect + ", actual=" + actual + ")");
    }
    static void eqStr(String expect, String actual, String msg) {
        check(expect.equals(actual), msg + " (expect=" + expect + ", actual=" + actual + ")");
    }
    static void eqList(String expect, String msg) {
        String actual = CLICKS.toString();
        check(expect.equals(actual), msg + " (expect=" + expect + ", actual=" + actual + ")");
        CLICKS.clear();
    }

    static final class NoStateDrawable extends Drawable {
        public Drawable.ConstantState getConstantState() { return null; }
        public int getIntrinsicWidth() { return 40; }
        public int getIntrinsicHeight() { return 40; }
    }

    static final class Fixture {
        final Activity activity;
        final Rail rail;
        final d fragment;
        final LinearLayout toolbar, nativeBar, colorSource;
        final ImageView[] icons = new ImageView[4];
        final Drawable[] sources = new Drawable[4];
        final TextView nativeAddress;

        Fixture() {
            activity = new Activity();
            activity.contentView = new LinearLayout(activity);
            Rail.Actions actions = new Rail.Actions() {
                public void select(int index) {}
                public void close(int index) {}
                public void create() {}
                public void resize(int widthPx) {}
            };
            rail = new Rail(activity, actions);
            fragment = new d();
            fragment.T = new ViewGroup(activity);
            fragment.A0 = toolbar = new LinearLayout(activity);
            toolbar.setLayoutParams(new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, 48));
            toolbar.setHeight(48);
            fragment.x0 = nativeBar = new LinearLayout(activity);
            nativeBar.addView(new View(activity));
            fragment.y0 = colorSource = new LinearLayout(activity);
            colorSource.setHeight(0);
            fragment.y0.setHeight(0);
            fragment.visibleFlag = true;
            fragment.X0 = 0;
            toolbar.addView(nativeBar);
            toolbar.addView(colorSource);
            fragment.A0 = toolbar;
            fragment.s0 = new android.widget.FrameLayout(activity);
            fragment.y0 = colorSource;
            fragment.v0 = new ImageView(activity);
            fragment.t0 = new android.widget.ProgressBar(activity);
            fragment.B0 = new ViewGroup(activity);
            fragment.z0 = new d.Z0();
            nativeAddress = new TextView(activity);
            nativeAddress.setTextColor(0xff00ff00);
            nativeAddress.setOnClickListener(new View.OnClickListener() {
                public void onClick(View v) { CLICKS.add("address"); }
            });
            fragment.z0.n = nativeAddress;
            String[] names = {"r", "s", "t", "v"};
            int[] positions = {1, 2, 3, 5};
            int[] ids = {aw.r, aw.s, aw.t, aw.v};
            for (int i = 0; i < 4; i++) {
                nativeBar.addView(new View(activity));
                ImageView icon = new ImageView(activity);
                icon.setId(ids[i]);
                final String name = names[i];
                icon.setOnClickListener(new View.OnClickListener() {
                    public void onClick(View v) { CLICKS.add("icon:" + name); }
                });
                icon.setContentDescription(name);
                Drawable src;
                if (i == 0) {
                    src = new ColorDrawable(0xff112233);
                    src.setColorFilter(new PorterDuffColorFilter(0xff445566, PorterDuff.Mode.SRC_IN));
                } else if (i == 1) {
                    src = new NoStateDrawable();
                    src.setBounds(0, 0, 40, 40);
                } else {
                    src = new ColorDrawable(0xff778899 + i);
                }
                sources[i] = src;
                icon.setImageDrawable(src);
                icons[i] = icon;
                nativeBar.addView(icon);
            }
        }
        LinearLayout navSlot() { return (LinearLayout) rail.navigationSlot(); }
        LinearLayout iconsOf(LinearLayout nav) { return (LinearLayout) nav.getChildAt(0); }
        TextView entryOf(LinearLayout nav) { return (TextView) nav.getChildAt(1); }
    }

    public static void main(String[] args) {
        Fixture f = new Fixture();
        CompactNav nav = new CompactNav(f.activity, f.rail);
        eqInt(0, f.rail.setNavigationCount, "no navigation before sync");
        eqInt(48, f.toolbar.getLayoutParams().height, "native toolbar height before sync");

        nav.sync(f.fragment);
        eqInt(1, f.rail.setNavigationCount, "first sync mounts navigation once");
        eqInt(1, f.rail.matchToolbarCount, "first sync matches toolbar once");
        eqInt(0, f.toolbar.getLayoutParams().height, "native toolbar collapsed by lp");
        eqInt(0, f.toolbar.getHeight(), "native toolbar collapsed height after layout");
        LinearLayout wideNav = f.navSlot();
        check(wideNav != null, "navigation slot present");
        eqInt(LinearLayout.VERTICAL, wideNav.getOrientation(), "nav is VERTICAL");
        eqInt(2, wideNav.getChildCount(), "nav has icons + entry");
        LinearLayout wideIcons = f.iconsOf(wideNav);
        check(wideNav.getChildAt(0) == wideIcons, "icons is a child of nav");
        eqInt(LinearLayout.HORIZONTAL, wideIcons.getOrientation(), "196px icons HORIZONTAL");
        eqInt(4, wideIcons.getChildCount(), "4 icons mounted");
        TextView wideEntry = f.entryOf(wideNav);
        eqStr("地址 / 搜索", wideEntry.getText().toString(), "wide entry label");
        eqInt(0xff394451, wideEntry.getCurrentTextColor(), "entry uses soft slate text, not native green");
        check(wideEntry.getCurrentTextColor() != 0xff00ff00, "entry ignores native foreground color");
        eqInt(12, Math.round(wideEntry.getTextSize()), "entry text size 12sp");
        check(wideEntry.isSingleLine(), "entry single line");
        check(wideEntry.getBackground() instanceof StateListDrawable, "entry has state-list pill background");
        StateListDrawable entryBg = (StateListDrawable) wideEntry.getBackground();
        Drawable restBg = entryBg.current(false, false);
        Drawable pressBg = entryBg.current(true, false);
        Drawable focusBg = entryBg.current(false, true);
        check(restBg instanceof GradientDrawable, "rest background gradient");
        check(pressBg instanceof GradientDrawable && pressBg != restBg, "pressed layer distinct");
        check(focusBg != null, "focused layer present");
        eqInt(0, ((GradientDrawable) restBg).shape, "rest is rectangle");
        eqInt(0xFFE1E6EC, ((GradientDrawable) restBg).color, "rest colour soft grey-blue");
        eqInt(9, Math.round(((GradientDrawable) restBg).cornerRadius), "rest corner radius 9");
        eqInt(0xFFD3DAE3, ((GradientDrawable) pressBg).color, "pressed colour deeper grey-blue");
        eqInt(0, wideEntry.getPaddingTop(), "entry no vertical padding");
        LinearLayout.LayoutParams elp = (LinearLayout.LayoutParams) wideEntry.getLayoutParams();
        eqInt(8, elp.leftMargin, "entry left inset 8");
        eqInt(8, elp.rightMargin, "entry right inset 8");
        eqInt(36, elp.height, "entry height 36dp");
        check(wideEntry.isFocusable(), "entry focusable");
        check(wideEntry.isClickable(), "entry clickable");
        for (int i = 0; i < 4; i++) {
            View child = wideIcons.getChildAt(i);
            check(child instanceof ImageView, "icon " + i + " is ImageView");
            ImageView copy = (ImageView) child;
            Drawable d = copy.getDrawable();
            check(d != null && d != f.sources[i], "icon " + i + " uses copied drawable");
            if (i != 1) check(d.mutated, "icon " + i + " drawable mutated");
            check(d.getColorFilter() != null, "icon " + i + " color filter set");
            if (i == 0) {
                // Native icon 0 carried a foreground filter; the copy must not inherit it...
                check(d.getColorFilter() != f.sources[0].getColorFilter(), "copy does not share native filter");
                check(f.sources[0].getColorFilter() instanceof PorterDuffColorFilter, "source filter still attached");
                eqInt(0xff445566, ((PorterDuffColorFilter) f.sources[0].getColorFilter()).color, "source filter untouched");
            }
            check(d.getColorFilter() instanceof PorterDuffColorFilter, "soft icon filter generated " + i);
            PorterDuffColorFilter pcf = (PorterDuffColorFilter) d.getColorFilter();
            eqInt(0xFF45505E, pcf.color, "icon tint soft slate " + i);
            eqStr(PorterDuff.Mode.SRC_IN.name(), pcf.mode.name(), "icon filter mode " + i);
            if (i == 1) check(d instanceof BitmapDrawable, "bitmap fallback for no-state drawable");
            check(copy.getBackground() instanceof StateListDrawable, "icon pressed feedback present " + i);
            StateListDrawable ibg = (StateListDrawable) copy.getBackground();
            Drawable irest = ibg.current(false, false);
            Drawable ipress = ibg.current(true, false);
            Drawable ifocus = ibg.current(false, true);
            check(irest instanceof ColorDrawable, "icon at rest transparent");
            eqInt(0, ((ColorDrawable) irest).color, "icon rest colour transparent");
            check(ipress instanceof GradientDrawable, "icon pressed washed pill");
            eqInt(0xFFD3DAE3, ((GradientDrawable) ipress).color, "icon pressed soft colour");
            check(ifocus instanceof GradientDrawable, "icon focus wash");
            eqInt(0xFFE8EBEF, ((GradientDrawable) ifocus).color, "icon focus soft colour");
            eqInt(10, copy.getPaddingLeft(), "padding left " + i);
            eqInt(10, copy.getPaddingTop(), "padding top " + i);
            eqInt(10, copy.getPaddingRight(), "padding right " + i);
            eqInt(10, copy.getPaddingBottom(), "padding bottom " + i);
            eqStr(ImageView.ScaleType.FIT_CENTER.name(), copy.getScaleType().name(), "scale type " + i);
            check(copy.isClickable(), "icon " + i + " clickable");
            LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) copy.getLayoutParams();
            eqInt(0, lp.width, "wide icon width=0 " + i);
            eqInt(40, lp.height, "wide icon height=40 " + i);
            check(Math.abs(lp.weight - 1f) < 0.001f, "wide icon weight=1 " + i);
            copy.performClick();
        }
        eqList("[icon:r, icon:s, icon:t, icon:v]", "four icon clicks forwarded to native sources");

        wideEntry.performClick();
        eqInt(48, f.toolbar.getLayoutParams().height, "entry expands toolbar height");
        eqInt(48, f.toolbar.getHeight(), "entry expands toolbar measured height");
        eqStr("收起", wideEntry.getText().toString(), "entry becomes 收起");
        eqList("[address]", "expanding entry clicks native address");
        wideEntry.performClick();
        eqInt(0, f.toolbar.getLayoutParams().height, "entry collapses toolbar height");
        eqInt(0, f.toolbar.getHeight(), "entry collapses toolbar measured height");
        eqStr("地址 / 搜索", wideEntry.getText().toString(), "entry returns to label");
        eqList("[]", "collapsing does not click native address");

        int mountCount = f.rail.setNavigationCount;
        int matchBefore = f.rail.matchToolbarCount;
        for (int t = 0; t < 5; t++) nav.sync(f.fragment);
        eqInt(mountCount, f.rail.setNavigationCount, "repeated sync does not rebuild");
        eqInt(matchBefore + 5, f.rail.matchToolbarCount, "matchToolbar called every tick");
        check(f.navSlot() == wideNav, "same nav slot across repeated ticks");
        check(f.iconsOf(f.navSlot()).getChildCount() == 4, "icons remain in nav after ticks");
        eqInt(0, f.toolbar.getHeight(), "collapsed toolbar stays 0 after repeated ticks");
        eqList("[]", "no phantom clicks on repeated ticks");

        f.rail.setCollapsed(true);
        nav.sync(f.fragment);
        LinearLayout narrowNav = f.navSlot();
        check(narrowNav != null && narrowNav != wideNav, "width switch rebuilds nav slot");
        eqInt(LinearLayout.VERTICAL, narrowNav.getOrientation(), "narrow nav VERTICAL");
        LinearLayout narrowIcons = f.iconsOf(narrowNav);
        check(narrowNav.getChildAt(0) == narrowIcons, "narrow icons is a child of nav");
        eqInt(LinearLayout.VERTICAL, narrowIcons.getOrientation(), "60px icons VERTICAL");
        eqInt(4, narrowIcons.getChildCount(), "4 narrow icons mounted");
        TextView narrowEntry = f.entryOf(narrowNav);
        eqStr("地址", narrowEntry.getText().toString(), "narrow entry label");
        eqInt(0, f.toolbar.getHeight(), "rebuild keeps toolbar collapsed");
        LinearLayout.LayoutParams narrowLp = (LinearLayout.LayoutParams) narrowIcons.getChildAt(0).getLayoutParams();
        eqInt(ViewGroup.LayoutParams.MATCH_PARENT, narrowLp.width, "narrow icon width MATCH_PARENT");
        eqInt(40, narrowLp.height, "narrow icon height 40");
        narrowEntry.performClick();
        eqInt(48, f.toolbar.getLayoutParams().height, "narrow entry expands toolbar");
        eqStr("收起", narrowEntry.getText().toString(), "narrow entry becomes 收起");
        eqList("[address]", "narrow entry clicks native address");
        for (int t = 0; t < 3; t++) nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "expanded toolbar stays 48 after ticks");
        narrowEntry.performClick();
        eqInt(0, f.toolbar.getHeight(), "narrow entry collapses toolbar");
        eqStr("地址", narrowEntry.getText().toString(), "narrow entry label after collapse");

        f.rail.setCollapsed(false);
        narrowEntry.performClick();
        nav.sync(f.fragment);
        LinearLayout backWideNav = f.navSlot();
        TextView backWideEntry = f.entryOf(backWideNav);
        eqStr("收起", backWideEntry.getText().toString(), "expanded state preserved in label");
        eqInt(48, f.toolbar.getHeight(), "expanded state preserved across width rebuild");
        eqInt(LinearLayout.HORIZONTAL, f.iconsOf(backWideNav).getOrientation(), "back to wide horizontal icons");
        for (int t = 0; t < 3; t++) nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "expanded toolbar stable across ticks");
        backWideEntry.performClick();
        eqInt(0, f.toolbar.getHeight(), "wide entry collapses toolbar");
        eqStr("地址 / 搜索", backWideEntry.getText().toString(), "wide entry label after collapse");
        backWideEntry.performClick();
        eqInt(48, f.toolbar.getHeight(), "wide entry expands toolbar again");
        eqStr("收起", backWideEntry.getText().toString(), "wide entry becomes 收起 again");

        nav.restore();
        eqInt(48, f.toolbar.getLayoutParams().height, "restore resets toolbar height");
        eqInt(48, f.toolbar.getHeight(), "restore resets toolbar measured height");
        check(f.rail.navigationSlot() == null, "restore clears rail navigation");

        nav.sync(f.fragment);
        check(f.navSlot() != null, "remount collapses toolbar");
        eqInt(0, f.toolbar.getHeight(), "remount resets measured height");
        // --- native resets the bar height while mounted and not expanded: hide again -----
        f.toolbar.setHeight(48);
        f.toolbar.getLayoutParams().height = 48;
        nav.sync(f.fragment);
        eqInt(0, f.toolbar.getLayoutParams().height, "native height reset re-collapses layout height");
        eqInt(0, f.toolbar.getHeight(), "native height reset re-collapses measured height");
        // --- user expanded explicitly: native height ticks must NOT be undone -------------
        f.rail.setCollapsed(false);
        nav.sync(f.fragment);
        f.entryOf(f.navSlot()).performClick();
        eqInt(48, f.toolbar.getHeight(), "explicit expand restores height");
        CLICKS.clear();
        for (int t = 0; t < 4; t++) nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "explicit expand survives native ticks");
        eqStr("收起", f.entryOf(f.navSlot()).getText().toString(), "explicit expand keeps 收起 label");
        CLICKS.clear();
        nav.restore();

        // --- readiness only needs lp.height > 0, even before first layout -----------------
        f.toolbar.setHeight(0);
        nav.sync(f.fragment);
        check(f.navSlot() != null, "readyToHide accepts lp.height>0 before layout");
        eqInt(0, f.toolbar.getLayoutParams().height, "pre-layout mount zeroes layout height");
        nav.restore();
        f.toolbar.setHeight(48);

        f.fragment.X0 = 1;
        nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "X0!=0 keeps toolbar and restores");
        check(f.rail.navigationSlot() == null, "X0!=0 leaves no navigation");
        f.fragment.X0 = 0;

        f.fragment.y0.setHeight(8);
        nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "colorSource height!=0 keeps toolbar");
        check(f.rail.navigationSlot() == null, "colorSource height!=0 leaves no navigation");
        f.fragment.y0.setHeight(0);

        f.toolbar.removeView(f.nativeBar);
        nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "missing nativeBar keeps toolbar");
        check(f.rail.navigationSlot() == null, "missing nativeBar leaves no navigation");
        f.toolbar.addView(f.nativeBar);

        nav.sync(f.fragment);
        check(f.navSlot() != null, "re-adding nativeBar recovers mount");
        f.fragment.z0.n = null;
        nav.sync(f.fragment);
        eqInt(48, f.toolbar.getHeight(), "missing nativeAddress restores toolbar");
        check(f.rail.navigationSlot() == null, "missing nativeAddress leaves no navigation");
        f.fragment.z0.n = f.nativeAddress;

        nav.sync(f.fragment);
        check(f.navSlot() != null, "restored nativeAddress recovers mount");
        nav.restore();
        eqInt(48, f.toolbar.getLayoutParams().height, "final restore resets toolbar");
        check(f.rail.navigationSlot() == null, "final restore clears rail navigation");

        System.out.println("RESULT passed=" + passed + " failed=" + failed);
        System.exit(failed == 0 ? 0 : 1);
    }
}
"""


def main():
    keep = "--keep" in sys.argv[1:]
    nav_path = COMPACT_NAV if COMPACT_NAV.is_file() else CANDIDATE_NAV
    if not nav_path.is_file():
        print("WAITING_FOR_COMPACTNAV: %s (candidate also missing: %s)" % (COMPACT_NAV, CANDIDATE_NAV))
        return 2
    print("COMPACTNAV_SOURCE=%s" % nav_path.resolve())
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        print("javac/java not on PATH")
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="viapad_nav_smoke_"))
    try:
        src = tmp / "gen"
        out = tmp / "classes"
        out.mkdir(parents=True)
        sources = []
        for rel, text in STUBS.items():
            p = src / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text.lstrip("\n"), encoding="utf-8", newline="\n")
            sources.append(str(p))
        test = src / "dev" / "viapad" / "NavSmoke.java"
        test.parent.mkdir(parents=True, exist_ok=True)
        test.write_text(TEST_JAVA.lstrip("\n"), encoding="utf-8", newline="\n")
        sources.append(str(test))
        sources.append(str(nav_path))
        soft_theme = PROD / "SoftTheme.java"
        if not soft_theme.is_file():
            print("MISSING SoftTheme.java next to CompactNav: %s" % soft_theme)
            return 2
        sources.append(str(soft_theme))

        compile_cmd = [javac, "-encoding", "UTF-8", "-Xlint:none", "-d", str(out)] + sources
        cp = subprocess.run(compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        if cp.returncode != 0:
            print("JAVAC FAILED rc=%d" % cp.returncode)
            err = cp.stdout.decode("utf-8", errors="replace")
            sys.stdout.write(err.encode("ascii", errors="backslashreplace").decode("ascii"))
            if keep:
                print("kept: %s" % tmp)
            return 1

        run = subprocess.run(
            [java, "-Dfile.encoding=UTF-8", "-cp", str(out), "dev.viapad.NavSmoke"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        text = run.stdout.decode("utf-8", errors="replace")
        try:
            sys.stdout.write(text)
        except UnicodeEncodeError:
            sys.stdout.write(text.encode("ascii", errors="backslashreplace").decode("ascii"))
        print("java rc=%d" % run.returncode)
        if keep:
            print("kept: %s" % tmp)
        return 0 if run.returncode == 0 else 1
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
