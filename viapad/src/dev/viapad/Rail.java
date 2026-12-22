package dev.viapad;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewConfiguration;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/**
 * Vertical tab rail for the tablet browser.
 *
 * <p>Pure native Android views, no resources and no custom fonts. Expanded it is a 196dp
 * column of titled rows; collapsed it is a 60dp column of numeric pips. Width changes are
 * reported through {@link Actions#resize(int)} so the page area can follow.</p>
 */
public final class Rail extends LinearLayout {

    /** Host callbacks. The rail owns no tab state of its own beyond the last snapshot. */
    public interface Actions {
        void select(int index);

        void close(int index);

        void create();

        void resize(int widthPx);
    }

    private static final int EXPANDED_DP = 196;
    private static final int COLLAPSED_DP = 60;
    private static final int MIN_EXPANDED_DP = 148;
    private static final int MAX_EXPANDED_DP = 360;
    private static final int EDGE_HANDLE_DP = 20;
    private static final int ROW_DP = 44;
    private static final int HEADER_DP = 40;

    /** App-private store: collapsed flag and the user's expanded width in dp. */
    private static final String PREFS = "viapad_rail_state";
    private static final String KEY_COLLAPSED = "collapsed";
    private static final String KEY_EXPANDED_DP = "expanded_dp";

    private final Activity activity;
    private final Actions actions;
    private final float density;
    private final SharedPreferences prefs;

    private final LinearLayout header;
    private final TextView headerLabel;
    private final Glyph chevron;
    private final ScrollView scroller;
    private final LinearLayout column;
    private final LinearLayout newRow;
    private final Glyph plusGlyph;
    private final TextView newLabel;
    private View navSlot;

    private List<String> titles = new ArrayList<String>();
    private int active = -1;
    private boolean collapsed;
    private int widthPx;
    private Runnable pendingScroll;
    private RailMotion motion;
    private int savedExpandedPx;

    private boolean edgeDown;
    private boolean handleDown;
    private boolean longPressed;
    private boolean dragging;
    private float downX;
    private float downY;
    private int dragStartWidth;
    private int dragVisualWidth;
    private Runnable longPress;
    private final Paint handlePaint = new Paint(Paint.ANTI_ALIAS_FLAG);

    private Palette palette;

    public Rail(Activity a, Actions actions) {
        super(a);
        this.activity = a;
        this.actions = actions;
        this.density = a.getResources().getDisplayMetrics().density;
        this.palette = Palette.read(a);
        this.prefs = a.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        this.motion = new RailMotion(a, this);
        this.savedExpandedPx = clampExpandedDp(prefs.getInt(KEY_EXPANDED_DP, EXPANDED_DP));
        this.collapsed = prefs.getBoolean(KEY_COLLAPSED, false);
        handlePaint.setStyle(Paint.Style.STROKE);
        handlePaint.setStrokeCap(Paint.Cap.ROUND);
        handlePaint.setStrokeWidth(2f * density);
        handlePaint.setColor(palette.mutedText);

        setOrientation(VERTICAL);
        setClipToPadding(false);
        setSaveEnabled(false);
        setBackground(new Panel(palette));

        header = new LinearLayout(a);
        header.setOrientation(HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(10), 0, dp(8), 0);

        chevron = new Glyph(a, collapsed ? Glyph.RIGHT : Glyph.LEFT);
        chevron.setClickable(true);
        chevron.setFocusable(true);
        chevron.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) {
                setCollapsed(!collapsed);
            }
        });
        LinearLayout.LayoutParams chevLp = new LinearLayout.LayoutParams(dp(40), dp(40));
        chevLp.rightMargin = dp(6);
        chevron.setLayoutParams(chevLp);
        chevron.setContentDescription(collapsed ? "展开标签栏" : "收窄标签栏");
        header.addView(chevron);

        headerLabel = new TextView(a);
        headerLabel.setText("标签");
        headerLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        headerLabel.setSingleLine(true);
        headerLabel.setLetterSpacing(0.06f);
        headerLabel.setGravity(Gravity.CENTER_VERTICAL);
        headerLabel.setLayoutParams(new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
        header.addView(headerLabel);

        addView(header, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(HEADER_DP)));

        scroller = new ScrollView(a);
        scroller.setFillViewport(true);
        scroller.setVerticalScrollBarEnabled(false);
        scroller.setOverScrollMode(View.OVER_SCROLL_NEVER);
        scroller.setClipToPadding(false);

        column = new LinearLayout(a);
        column.setOrientation(VERTICAL);
        column.setPadding(dp(6), 0, dp(6), dp(2));
        scroller.addView(column, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        addView(scroller, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        newRow = new LinearLayout(a);
        newRow.setOrientation(HORIZONTAL);
        newRow.setGravity(Gravity.CENTER_VERTICAL);
        newRow.setPadding(dp(10), 0, dp(10), 0);
        newRow.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) {
                if (actions != null) {
                    actions.create();
                }
            }
        });
        newRow.setContentDescription("新建标签页");
        newRow.setFocusable(true);

        Glyph plus = new Glyph(a, Glyph.PLUS);
        plusGlyph = plus;
        LinearLayout.LayoutParams plusLp = new LinearLayout.LayoutParams(dp(18), dp(18));
        plusLp.rightMargin = dp(8);
        plus.setLayoutParams(plusLp);
        plus.setClickable(false);
        plus.setFocusable(false);
        plus.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        newRow.addView(plus);

        newLabel = new TextView(a);
        newLabel.setText("新建");
        newLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        newLabel.setSingleLine(true);
        newLabel.setGravity(Gravity.CENTER_VERTICAL);
        newLabel.setClickable(false);
        newLabel.setFocusable(false);
        newLabel.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT));
        newRow.addView(newLabel);

        LinearLayout.LayoutParams newOuter = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(44));
        newOuter.leftMargin = dp(8);
        newOuter.rightMargin = dp(8);
        newOuter.bottomMargin = dp(8);
        addView(newRow, newOuter);

        widthPx = collapsed ? dp(COLLAPSED_DP) : savedExpandedPx;
        applyPalette();
        setMinimumWidth(widthPx);
        updateHeader();
    }

    // ---------------------------------------------------------------- public API

    /**
     * Inserts a host-provided control strip directly under the header. The rail never builds
     * navigation buttons itself: the pack hands over one composed view and it lays out at
     * MATCH_PARENT / WRAP_CONTENT. Passing null removes the slot.
     */
    public void setNavigation(View controls) {
        if (controls != null && controls == navSlot) {
            return;
        }
        if (navSlot != null) {
            removeView(navSlot);
            navSlot = null;
        }
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        if (controls == null) {
            return;
        }
        if (controls.getParent() instanceof ViewGroup) {
            ((ViewGroup) controls.getParent()).removeView(controls);
        }
        navSlot = controls;
        int at = indexOfChild(header) + 1;
        addView(controls, at, lp);
    }

    /** Kept for source compatibility; the rail now uses a fixed light palette. */
    public void matchToolbar(View toolbar) {
    }

    /** Current rail width in pixels; EXPANDED_DP or COLLAPSED_DP in dp. */
    public int widthPx() {
        return widthPx;
    }

    @Override
    public void setVisibility(int visibility) {
        super.setVisibility(visibility);
        if (visibility != VISIBLE) {
            clearLongPress();
            handleDown = false;
            if (dragging) {
                endDrag(true);
            }
            if (motion != null) {
                motion.finish();
            }
        }
    }

    /** Replaces the tab snapshot. An empty list renders no rows at all. */
    public void update(List<String> titles, int activeIndex) {
        if (dragging) {
            endDrag(true);
        }
        if (motion != null) {
            motion.finish();
        }
        List<String> copy = new ArrayList<String>();
        if (titles != null) {
            for (String t : titles) {
                copy.add(t == null ? "" : t);
            }
        }
        this.titles = copy;
        this.active = (activeIndex >= 0 && activeIndex < copy.size()) ? activeIndex : -1;
        rebuild();
    }

    // ---------------------------------------------------------------- layout

    @Override
    protected void onMeasure(int widthSpec, int heightSpec) {
        int exact = MeasureSpec.makeMeasureSpec(widthPx, MeasureSpec.EXACTLY);
        super.onMeasure(exact, heightSpec);
    }

    /** Handle is painted above all rows so it stays visible even over a close button. */
    @Override
    protected void dispatchDraw(Canvas canvas) {
        super.dispatchDraw(canvas);
        float x = getWidth() - handlePaint.getStrokeWidth() * 1.5f;
        float mid = getHeight() / 2f;
        float half = 22f * density;
        canvas.drawLine(x, mid - half, x, mid + half, handlePaint);
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        clearLongPress();
        if (dragging) {
            endDrag(true);
        }
        if (motion != null) {
            motion.finish();
        }
        palette = Palette.read(activity);
        setBackground(new Panel(palette));
        savedExpandedPx = clampExpandedDp(prefs.getInt(KEY_EXPANDED_DP, EXPANDED_DP));
        if (!collapsed && widthPx != savedExpandedPx) {
            applyWidth(savedExpandedPx);
        }
        applyPalette();
        rebuild();
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        Palette fresh = Palette.read(activity);
        if (!fresh.equals(palette)) {
            palette = fresh;
            setBackground(new Panel(palette));
            applyPalette();
            rebuild();
        }
    }

    @Override
    protected void onDetachedFromWindow() {
        clearLongPress();
        dragging = false;
        handleDown = false;
        if (motion != null) {
            motion.abort();
        }
        super.onDetachedFromWindow();
    }

    /** One-time visual capture at an arbitrary width; committed width is untouched. */
    Bitmap snapshot(int captureW) {
        int h = getHeight();
        if (h <= 0 || captureW <= 0) {
            return null;
        }
        int committed = widthPx;
        int left = getLeft();
        int top = getTop();
        int bottom = getBottom();
        Bitmap bm = Bitmap.createBitmap(captureW, h, Bitmap.Config.ARGB_8888);
        if (captureW == committed) {
            draw(new Canvas(bm));
            return bm;
        }
        try {
            widthPx = captureW;
            measure(MeasureSpec.makeMeasureSpec(captureW, MeasureSpec.EXACTLY),
                    MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
            layout(left, top, left + captureW, bottom);
            draw(new Canvas(bm));
        } finally {
            widthPx = committed;
            measure(MeasureSpec.makeMeasureSpec(committed, MeasureSpec.EXACTLY),
                    MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
            layout(left, top, left + committed, bottom);
        }
        return bm;
    }

    // ---------------------------------------------------------------- edge drag

    @Override
    public boolean onInterceptTouchEvent(MotionEvent e) {
        int action = e.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            downX = e.getX();
            downY = e.getY();
            longPressed = false;
            dragging = false;
            handleDown = false;
            edgeDown = false;
            clearLongPress();
            if (inHandleHotspot(downX, downY)) {
                handleDown = true;
                longPress = new Runnable() {
                    @Override
                    public void run() {
                        onHandleLongPress();
                    }
                };
                postDelayed(longPress, ViewConfiguration.getLongPressTimeout());
                return true;
            }
            edgeDown = downX >= getWidth() - dp(EDGE_HANDLE_DP);
            return false;
        }
        if (handleDown || !edgeDown || longPressed) {
            return false;
        }
        if (action == MotionEvent.ACTION_MOVE) {
            float dx = e.getX() - downX;
            float dy = e.getY() - downY;
            float slop = ViewConfiguration.get(activity).getScaledTouchSlop();
            if (Math.abs(dx) > slop && Math.abs(dx) > Math.abs(dy) * 1.2f) {
                return beginDrag(e.getX());
            }
            if (Math.abs(dy) > slop) {
                clearLongPress();
                edgeDown = false;
            }
        } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            clearLongPress();
            edgeDown = false;
        }
        return false;
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        if (handleDown) {
            return onHandleTouch(e);
        }
        if (dragging) {
            return onDragTouch(e);
        }
        return super.onTouchEvent(e);
    }

    private boolean onHandleTouch(MotionEvent e) {
        int action = e.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            return true;
        }
        if (action == MotionEvent.ACTION_MOVE) {
            float dx = e.getX() - downX;
            float dy = e.getY() - downY;
            float slop = ViewConfiguration.get(activity).getScaledTouchSlop();
            if (Math.abs(dx) > slop || Math.abs(dy) > slop) {
                clearLongPress();
            }
            if (Math.abs(dx) > slop && Math.abs(dx) > Math.abs(dy) * 1.2f) {
                beginDrag(e.getX());
                return true;
            }
            return true;
        }
        if (action == MotionEvent.ACTION_UP) {
            clearLongPress();
            handleDown = false;
            if (longPressed) {
                longPressed = false;
                return true;
            }
            // Center handle owns only drag and long-press; plain taps are swallowed.
            return true;
        }
        if (action == MotionEvent.ACTION_CANCEL) {
            clearLongPress();
            handleDown = false;
            return true;
        }
        return true;
    }

    private boolean onDragTouch(MotionEvent e) {
        int action = e.getActionMasked();
        if (action == MotionEvent.ACTION_MOVE) {
            updateDrag(e.getX());
            return true;
        }
        if (action == MotionEvent.ACTION_UP) {
            endDrag(false);
            return true;
        }
        if (action == MotionEvent.ACTION_CANCEL) {
            endDrag(true);
            return true;
        }
        return true;
    }

    private boolean inHandleHotspot(float x, float y) {
        return x >= getWidth() - dp(EDGE_HANDLE_DP)
                && Math.abs(y - getHeight() / 2f) <= dp(40);
    }

    private boolean beginDrag(float x) {
        clearLongPress();
        edgeDown = false;
        handleDown = false;
        if (motion != null) {
            motion.finish();
        }
        dragging = true;
        dragStartWidth = widthPx;
        int min = minExpandedPx();
        int max = maxExpandedPx();
        if (motion != null) {
            motion.beginDrag(Math.max(max, dragStartWidth));
        }
        // Keep the committed layout at or below the smallest possible visual width, so
        // shrinking never reveals a gap; the visual layer covers the rest until release.
        int floor = Math.min(dragStartWidth, min);
        if (floor != widthPx) {
            commitWidth(floor);
        }
        updateDrag(x);
        return true;
    }

    private void updateDrag(float x) {
        int min = collapsed ? dp(COLLAPSED_DP) : minExpandedPx();
        int max = maxExpandedPx();
        int want = clamp(dragStartWidth + Math.round(x - downX), min, max);
        dragVisualWidth = want;
        if (motion != null) {
            motion.setVisual(want);
        }
    }

    private void endDrag(boolean cancel) {
        dragging = false;
        int start = dragStartWidth;
        int visual = dragVisualWidth;
        if (cancel) {
            if (motion != null) {
                motion.end();
            }
            commitWidth(start);
            return;
        }
        int min = minExpandedPx();
        if (collapsed && visual < min) {
            collapsed = true;
            prefs.edit().putBoolean(KEY_COLLAPSED, true).apply();
            commitWidth(dp(COLLAPSED_DP));
            if (motion != null) {
                motion.end();
            }
            updateHeader();
            applyPalette();
            rebuild();
            return;
        }
        int target = clamp(visual, min, maxExpandedPx());
        collapsed = false;
        savedExpandedPx = target;
        prefs.edit().putBoolean(KEY_COLLAPSED, false)
                .putInt(KEY_EXPANDED_DP, Math.round(target / density)).apply();
        commitWidth(target);
        if (motion != null) {
            motion.end();
        }
        chevron.setKind(Glyph.LEFT);
        chevron.setContentDescription("收窄标签栏");
        updateHeader();
        applyPalette();
        rebuild();
    }

    private void onHandleLongPress() {
        longPressed = true;
        edgeDown = false;
        savedExpandedPx = clampExpandedDp(EXPANDED_DP);
        prefs.edit().putBoolean(KEY_COLLAPSED, false)
                .putInt(KEY_EXPANDED_DP, EXPANDED_DP).apply();
        transition(false, savedExpandedPx);
    }

    private void clearLongPress() {
        if (longPress != null) {
            removeCallbacks(longPress);
            longPress = null;
        }
    }

    private int maxExpandedPx() {
        View root = activity.findViewById(android.R.id.content);
        int screen = root != null ? root.getWidth() : 0;
        if (screen <= 0) {
            screen = activity.getResources().getDisplayMetrics().widthPixels;
        }
        int ceiling = Math.min(dp(MAX_EXPANDED_DP), screen - dp(80));
        if (ceiling < dp(MIN_EXPANDED_DP)) {
            ceiling = Math.max(dp(60), screen - dp(48));
        }
        return Math.max(dp(60), ceiling);
    }

    private int minExpandedPx() {
        return Math.min(dp(MIN_EXPANDED_DP), maxExpandedPx());
    }

    /** Input is expanded width in dp; returns committed width in px. */
    private int clampExpandedDp(int expandedDp) {
        return clamp(dp(expandedDp), minExpandedPx(), maxExpandedPx());
    }

    private static int clamp(int v, int lo, int hi) {
        return Math.max(lo, Math.min(hi, v));
    }

    private void rebuild() {
        final int keep = scroller.getScrollY();
        final int want = active;
        updateHeader();
        column.removeAllViews();
        for (int i = 0; i < titles.size(); i++) {
            column.addView(buildRow(i, titles.get(i), i == active));
        }
        if (pendingScroll != null) {
            column.removeCallbacks(pendingScroll);
        }
        pendingScroll = new Runnable() {
            @Override
            public void run() {
                pendingScroll = null;
                int viewport = scroller.getHeight();
                if (want >= 0 && want < column.getChildCount() && viewport > 0) {
                    View row = column.getChildAt(want);
                    int top = row.getTop();
                    int bottom = row.getBottom();
                    if (top < keep) {
                        scroller.scrollTo(0, Math.max(0, top));
                        return;
                    }
                    if (bottom > keep + viewport) {
                        scroller.scrollTo(0, Math.max(0, bottom - viewport));
                        return;
                    }
                }
                int limit = Math.max(0, column.getHeight() - viewport);
                scroller.scrollTo(0, Math.min(keep, limit));
            }
        };
        column.post(pendingScroll);
    }

    private View buildRow(final int index, String title, boolean selected) {
        final Row row = new Row(activity, index, title, selected);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(ROW_DP));
        lp.bottomMargin = dp(2);
        row.setLayoutParams(lp);
        return row;
    }

    /** Header shows the live tab count; hidden while collapsed. */
    private void updateHeader() {
        String text = titles.isEmpty() ? "标签" : "标签 · " + titles.size();
        if (!text.contentEquals(headerLabel.getText())) {
            headerLabel.setText(text);
        }
    }

    private final class Row extends LinearLayout {
        Row(Context c, final int index, final String title, boolean selected) {
            super(c);
            setOrientation(HORIZONTAL);
            setGravity(Gravity.CENTER_VERTICAL);
            setPadding(dp(4), 0, dp(2), 0);
            setFocusable(true);
            setClickable(true);

            GradientDrawable shape = rounded(palette.itemBg, 10);
            if (selected) {
                shape.setColor(palette.selectedBg);
            }
            setBackground(ripple(shape, collapsed ? 10 : 8));

            // No accent bar: selection is one low-contrast pill and a heavier label only.
            setPadding(collapsed ? dp(2) : dp(8), 0, dp(2), 0);

            TextView label = new TextView(c);
            label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            label.setSingleLine(true);
            label.setEllipsize(android.text.TextUtils.TruncateAt.END);
            label.setMaxLines(1);
            label.setGravity(collapsed ? Gravity.CENTER : (Gravity.START | Gravity.CENTER_VERTICAL));
            label.setTextColor(selected ? palette.accentText : palette.text);
            label.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL), selected
                    ? Typeface.BOLD : Typeface.NORMAL);
            if (collapsed) {
                label.setText(String.valueOf(index + 1));
                label.setGravity(Gravity.CENTER);
                label.setEllipsize(null);
                label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
            } else {
                label.setText(title);
            }
            label.setLayoutParams(new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
            label.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            addView(label);

            if (!collapsed) {
                Glyph close = new Glyph(c, Glyph.CLOSE);
                close.setColor(palette.mutedText);
                close.setClickable(true);
                close.setFocusable(true);
                close.setAlpha(selected ? 1f : 0.45f);
                LinearLayout.LayoutParams closeLp = new LinearLayout.LayoutParams(dp(38), dp(38));
                close.setLayoutParams(closeLp);
                close.setContentDescription("关闭 " + title);
                close.setOnClickListener(new OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        if (actions != null) {
                            actions.close(index);
                        }
                    }
                });
                addView(close);
            }

            setContentDescription(collapsed
                    ? "第" + (index + 1) + "个标签" + (selected ? "，当前" : "")
                    : title + (selected ? "，当前标签" : ""));

            setOnClickListener(new OnClickListener() {
                @Override
                public void onClick(View v) {
                    if (actions != null) {
                        actions.select(index);
                    }
                }
            });
            setOnLongClickListener(new OnLongClickListener() {
                @Override
                public boolean onLongClick(View v) {
                    if (!collapsed) {
                        return false;
                    }
                    // Collapsed rows only carry a number: never close from here. Expand so the
                    // close key sits on an attached row the user can aim at.
                    setCollapsed(false);
                    return true;
                }
            });
        }
    }

    // ---------------------------------------------------------------- width

    private void setCollapsed(boolean value) {
        if (collapsed == value) {
            return;
        }
        transition(value, value ? dp(COLLAPSED_DP) : savedExpandedPx);
    }

    private void transition(boolean value, int target) {
        collapsed = value;
        prefs.edit().putBoolean(KEY_COLLAPSED, collapsed).apply();
        chevron.setKind(collapsed ? Glyph.RIGHT : Glyph.LEFT);
        chevron.setContentDescription(collapsed ? "展开标签栏" : "收窄标签栏");
        applyPalette();
        rebuild();
        if (motion != null) {
            motion.runTo(target);
        } else {
            applyWidth(target);
        }
    }

    /** Commits one layout width; called only at transition key points. */
    void commitWidth(int target) {
        if (target == widthPx) {
            return;
        }
        widthPx = target;
        setMinimumWidth(target);
        requestLayout();
        if (actions != null) {
            actions.resize(target);
        }
    }

    /** Single-step width change for non-animated initialisation. */
    private void applyWidth(int target) {
        commitWidth(target);
    }

    // ---------------------------------------------------------------- paint helpers

    private void applyPalette() {
        setBackground(new Panel(palette));
        handlePaint.setColor(palette.mutedText);
        if (motion != null) {
            motion.colors(palette.mutedText, palette.hairline);
        }
        headerLabel.setTextColor(palette.mutedText);
        chevron.setColor(palette.text);
        newRow.setBackground(ripple(rounded(palette.newBg, 8), 8));
        plusGlyph.setColor(palette.accentText);
        newLabel.setTextColor(palette.accentText);
        newLabel.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL), Typeface.NORMAL);

        headerLabel.setVisibility(collapsed ? View.GONE : View.VISIBLE);
        newLabel.setVisibility(collapsed ? View.GONE : View.VISIBLE);
        LinearLayout.LayoutParams plusLp = (LinearLayout.LayoutParams) plusGlyph.getLayoutParams();
        int side = dp(18);
        int gap = collapsed ? 0 : dp(8);
        if (plusLp.width != side || plusLp.height != side || plusLp.rightMargin != gap) {
            plusLp.width = side;
            plusLp.height = side;
            plusLp.rightMargin = gap;
            plusGlyph.setLayoutParams(plusLp);
        }
        newRow.setGravity(collapsed ? Gravity.CENTER : Gravity.CENTER_VERTICAL);
    }

    private GradientDrawable rounded(int color, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.RECTANGLE);
        d.setCornerRadius(dp(radiusDp));
        d.setColor(color);
        return d;
    }

    private Drawable ripple(Drawable content, int radiusDp) {
        GradientDrawable mask = new GradientDrawable();
        mask.setShape(GradientDrawable.RECTANGLE);
        mask.setCornerRadius(dp(radiusDp));
        mask.setColor(Color.WHITE);
        return new RippleDrawable(ColorStateList.valueOf(palette.ripple), content, mask);
    }

    private int dp(int value) {
        return Math.round(value * density);
    }

    // ---------------------------------------------------------------- widgets

    /** Chevron / plus / close marks drawn with strokes, so no font or drawable is needed. */
    private static final class Glyph extends View {
        static final int PLUS = 0;
        static final int LEFT = 1;
        static final int RIGHT = 2;
        static final int CLOSE = 3;

        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        private int kind;

        Glyph(Context c, int kind) {
            super(c);
            this.kind = kind;
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setStrokeJoin(Paint.Join.ROUND);
            paint.setStrokeWidth(1.6f * c.getResources().getDisplayMetrics().density);
            paint.setColor(0xFF666666);
            // Decoration by default: only the chevron and close keys opt into touch.
            setClickable(false);
            setFocusable(false);
        }

        void setKind(int k) {
            if (kind != k) {
                kind = k;
                invalidate();
            }
        }

        void setColor(int color) {
            if (paint.getColor() != color) {
                paint.setColor(color);
                invalidate();
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            float w = getWidth();
            float h = getHeight();
            float cx = w / 2f;
            float cy = h / 2f;
            float s = Math.min(w, h);
            path.reset();
            switch (kind) {
                case PLUS: {
                    float r = s * 0.30f;
                    canvas.drawLine(cx - r, cy, cx + r, cy, paint);
                    canvas.drawLine(cx, cy - r, cx, cy + r, paint);
                    break;
                }
                case LEFT: {
                    float r = s * 0.16f;
                    path.moveTo(cx + r * 0.75f, cy - r);
                    path.lineTo(cx - r * 0.55f, cy);
                    path.lineTo(cx + r * 0.75f, cy + r);
                    canvas.drawPath(path, paint);
                    break;
                }
                case RIGHT: {
                    float r = s * 0.16f;
                    path.moveTo(cx - r * 0.75f, cy - r);
                    path.lineTo(cx + r * 0.55f, cy);
                    path.lineTo(cx - r * 0.75f, cy + r);
                    canvas.drawPath(path, paint);
                    break;
                }
                default: {
                    float r = s * 0.17f;
                    canvas.drawLine(cx - r, cy - r, cx + r, cy + r, paint);
                    canvas.drawLine(cx + r, cy - r, cx - r, cy + r, paint);
                    break;
                }
            }
        }
    }

    /** Flat panel with a single hairline on the trailing edge. */
    private final class Panel extends Drawable {
        private final Palette p;
        private final Paint paint = new Paint();

        Panel(Palette p) {
            this.p = p;
        }

        @Override
        public void draw(Canvas canvas) {
            Rect b = getBounds();
            paint.setColor(p.surface);
            canvas.drawRect(b, paint);
            paint.setColor(p.hairline);
            float w = Math.max(1f, density * 0.75f);
            canvas.drawRect(b.right - w, b.top, b.right, b.bottom, paint);
        }

        @Override
        public void setAlpha(int alpha) {
        }

        @Override
        public void setColorFilter(android.graphics.ColorFilter cf) {
        }

        @Override
        public int getOpacity() {
            return android.graphics.PixelFormat.OPAQUE;
        }
    }

    private static final class Palette {
        int surface;
        int hairline;
        int text;
        int mutedText;
        int itemBg;
        int selectedBg;
        int accent;
        int accentText;
        int newBg;
        int ripple;
        boolean dark;

        static Palette read(Context c) {
            return from(SoftTheme.SURFACE);
        }

        /** Fixed light chrome: toolbar or system night mode never pulls the rail black. */
        static Palette from(int ignored) {
            Palette p = new Palette();
            p.surface = SoftTheme.SURFACE;
            p.hairline = SoftTheme.HAIRLINE;
            p.text = SoftTheme.TEXT;
            p.mutedText = SoftTheme.TEXT_MUTED;
            p.itemBg = SoftTheme.ITEM_BG;
            p.selectedBg = SoftTheme.SELECTED_BG;
            p.accent = SoftTheme.ACCENT;
            p.accentText = SoftTheme.SELECTED_TEXT;
            p.newBg = SoftTheme.NEW_BG;
            p.ripple = SoftTheme.RIPPLE;
            p.dark = false;
            return p;
        }

        boolean equals(Palette o) {
            return o != null
                    && surface == o.surface && hairline == o.hairline && text == o.text
                    && mutedText == o.mutedText && itemBg == o.itemBg
                    && selectedBg == o.selectedBg && accent == o.accent
                    && accentText == o.accentText && newBg == o.newBg && ripple == o.ripple
                    && dark == o.dark;
        }
    }
}
