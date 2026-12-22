package dev.viapad;

import android.app.Activity;
import android.app.Application;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.ViewTreeObserver;
import android.view.WindowInsets;
import android.widget.FrameLayout;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;

/** Installs the vertical tab rail on the stock Via browser. */
public final class TabHost {
    private static final String TAG = "ViaPad";
    private static final long INTERVAL_MS = 500L;
    private static final String BROWSER_CLASS = "mark.via.browser.d";
    private static final String CONTENT_FIELD = "c";
    private static final Map<Activity, TabHost> INSTALLED = new WeakHashMap<Activity, TabHost>();
    private static final Map<Class<?>, Map<String, Method>> METHOD_CACHE =
            new WeakHashMap<Class<?>, Map<String, Method>>();
    private static final Map<Class<?>, Map<String, Field>> FIELD_CACHE =
            new WeakHashMap<Class<?>, Map<String, Field>>();

    private final Activity activity;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ViewGroup contentRoot;
    private final Rail rail;
    private final Map<View, Integer> baseMargin = new WeakHashMap<View, Integer>();

    private Object fragment;
    private TabSnapshot shown;
    private int appliedWidth = -1;
    private int committedWidth = -1;
    private CompactNav compactNav;
    private boolean compactNavDisabled;
    private boolean compactNavRestored;
    private boolean stopped;
    private boolean tickerRunning;
    private boolean widthAnimating;
    private boolean suppressDrawOnce;
    private boolean overlayMode;
    private boolean hiddenWhileMounted;
    private ViewGroup boundRoot;
    private ViewGroup boundContent;
    private boolean loggedMissing;
    private boolean loggedMounted;
    private boolean loggedCount;

    private final ViewTreeObserver.OnPreDrawListener preDraw =
            new ViewTreeObserver.OnPreDrawListener() {
                @Override
                public boolean onPreDraw() {
                    if (suppressDrawOnce) {
                        suppressDrawOnce = false;
                        return true;
                    }
                    if (stopped) {
                        return true;
                    }
                    if (!tickerRunning) {
                        return true;
                    }
                    if (activity.isFinishing() || activity.isDestroyed()) {
                        stop();
                        return true;
                    }
                    try {
                        return applyVisibilityFrame();
                    } catch (Throwable t) {
                        Log.w(TAG, "pre-draw visibility check failed");
                        return true;
                    }
                }
            };

    private final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            if (stopped || !tickerRunning) {
                return;
            }
            try {
                refreshIfVisible();
            } catch (Throwable t) {
                Log.w(TAG, "refresh failed");
            }
            if (!stopped && tickerRunning) {
                handler.postDelayed(this, INTERVAL_MS);
            }
        }
    };

    private final View.OnApplyWindowInsetsListener railInsetsListener =
            new View.OnApplyWindowInsetsListener() {
                @Override
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    rail.setPadding(insets.getSystemWindowInsetLeft(),
                            insets.getSystemWindowInsetTop(),
                            insets.getSystemWindowInsetRight(),
                            insets.getSystemWindowInsetBottom());
                    return insets;
                }
            };

    private final Application.ActivityLifecycleCallbacks lifecycle =
            new Application.ActivityLifecycleCallbacks() {
                @Override
                public void onActivityCreated(Activity a, Bundle savedInstanceState) {
                }

                @Override
                public void onActivityStarted(Activity a) {
                    if (a == activity) {
                        resumeTicker();
                    }
                }

                @Override
                public void onActivityResumed(Activity a) {
                    if (a == activity) {
                        resumeTicker();
                    }
                }

                @Override
                public void onActivityPaused(Activity a) {
                    if (a == activity) {
                        pauseTicker();
                    }
                }

                @Override
                public void onActivityStopped(Activity a) {
                    if (a == activity) {
                        pauseTicker();
                    }
                }

                @Override
                public void onActivitySaveInstanceState(Activity a, Bundle outState) {
                }

                @Override
                public void onActivityDestroyed(Activity a) {
                    if (a == activity) {
                        stop();
                    }
                }
            };

    private TabHost(Activity a) {
        this.activity = a;
        this.contentRoot = a.findViewById(android.R.id.content);
        Rail.Actions actions = new Rail.Actions() {
            @Override
            public void select(int index) {
                actOnIndex("U1", index);
            }

            @Override
            public void close(int index) {
                actOnIndex("A0", index);
            }

            @Override
            public void create() {
                callCreate();
            }

            @Override
            public void resize(int widthPx) {
                widthAnimating = false;
                committedWidth = widthPx;
                applyWidth(widthPx);
                if (rail.getVisibility() == View.VISIBLE) {
                    syncCompactNav(fragment);
                }
            }
        };
        this.rail = new Rail(a, actions);
        rail.setVisibility(View.GONE);
        rail.setOnApplyWindowInsetsListener(railInsetsListener);
    }

    public static void install(Activity a) {
        if (a == null) {
            return;
        }
        synchronized (INSTALLED) {
            if (INSTALLED.containsKey(a)) {
                return;
            }
            TabHost host = new TabHost(a);
            INSTALLED.put(a, host);
            host.start();
        }
    }

    /** Returns the host installed on this activity, or null. */
    public static TabHost forActivity(Activity a) {
        if (a == null) {
            return null;
        }
        synchronized (INSTALLED) {
            return INSTALLED.get(a);
        }
    }

    /** Rail calls this when a width animation or drag begins. */
    public void onRailWidthAnimationStart() {
        widthAnimating = true;
    }

    /** Rail calls this once at the final width; Actions.resize also ends the animation. */
    public void onRailWidthAnimationEnd(int finalWidthPx) {
        widthAnimating = false;
        committedWidth = finalWidthPx;
        if (stopped || !tickerRunning || rail.getVisibility() != View.VISIBLE) {
            return;
        }
        applyWidth(finalWidthPx);
        syncCompactNav(fragment);
    }

    private void start() {
        if (contentRoot == null) {
            Log.w(TAG, "content root missing");
            stop();
            return;
        }
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                rail.widthPx(), ViewGroup.LayoutParams.MATCH_PARENT);
        lp.gravity = Gravity.START;
        contentRoot.addView(rail, 0, lp);
        contentRoot.getViewTreeObserver().addOnPreDrawListener(preDraw);
        try {
            activity.getApplication().registerActivityLifecycleCallbacks(lifecycle);
        } catch (Throwable t) {
            Log.w(TAG, "lifecycle register failed");
        }
        tickerRunning = true;
        scheduleRefresh();
        Log.d(TAG, "installed");
    }

    private void stop() {
        if (stopped) {
            return;
        }
        restoreCompactNav();
        compactNav = null;
        stopped = true;
        widthAnimating = false;
        suppressDrawOnce = false;
        hiddenWhileMounted = false;
        pauseTicker();
        if (contentRoot != null) {
            contentRoot.getViewTreeObserver().removeOnPreDrawListener(preDraw);
        }
        try {
            activity.getApplication().unregisterActivityLifecycleCallbacks(lifecycle);
        } catch (Throwable t) {
            Log.w(TAG, "lifecycle unregister failed");
        }
        unbindCurrent();
        shown = null;
        ViewParent parent = rail.getParent();
        if (parent instanceof ViewGroup) {
            ((ViewGroup) parent).removeView(rail);
        }
        synchronized (INSTALLED) {
            INSTALLED.remove(activity);
        }
        Log.d(TAG, "stopped");
    }

    private void pauseTicker() {
        tickerRunning = false;
        handler.removeCallbacks(ticker);
    }

    private void resumeTicker() {
        if (stopped) {
            return;
        }
        tickerRunning = true;
        scheduleRefresh();
    }

    private void scheduleRefresh() {
        if (stopped || !tickerRunning) {
            return;
        }
        handler.removeCallbacks(ticker);
        handler.post(ticker);
    }

    private void hideRail() {
        if (overlayMode) {
            unbindCurrent();
            return;
        }
        restoreCompactNav();
        if (rail.getVisibility() == View.GONE && appliedWidth == -1) {
            shown = null;
            return;
        }
        rail.setVisibility(View.GONE);
        restoreMargins();
        shown = null;
    }

    private void unbindCurrent() {
        restoreCompactNav();
        if (boundRoot != null) {
            rail.setVisibility(View.GONE);
            ViewParent parent = rail.getParent();
            if (parent instanceof ViewGroup) {
                ((ViewGroup) parent).removeView(rail);
            }
            boundRoot = null;
            boundContent = null;
        }
        restoreMargins();
        overlayMode = false;
        hiddenWhileMounted = false;
        if (!stopped && contentRoot != null && rail.getParent() != contentRoot) {
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                    rail.widthPx(), ViewGroup.LayoutParams.MATCH_PARENT);
            lp.gravity = Gravity.START;
            contentRoot.addView(rail, 0, lp);
        }
    }

    private void mountRoot(ViewGroup root, ViewGroup content) {
        if (overlayMode && (boundRoot != root || boundContent != content)) {
            unbindCurrent();
        } else {
            restoreMargins();
        }
        ViewParent parent = rail.getParent();
        if (parent instanceof ViewGroup) {
            ((ViewGroup) parent).removeView(rail);
        }
        overlayMode = true;
        boundRoot = root;
        boundContent = content;
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                railWidth(), ViewGroup.LayoutParams.MATCH_PARENT);
        lp.gravity = Gravity.START;
        root.addView(rail, root.getChildCount(), lp);
        rail.setVisibility(View.VISIBLE);
        applyWidth(railWidth());
        rail.requestApplyInsets();
        syncCompactNav(fragment);
    }

    private static ViewGroup asViewGroup(Object value) {
        return value instanceof ViewGroup ? (ViewGroup) value : null;
    }

    private static boolean isRootView(Object fragment, ViewGroup root) {
        if (root == null || field(fragment, "q0") != root) {
            return false;
        }
        ViewGroup content = asViewGroup(field(root, CONTENT_FIELD));
        return content != null && content.getParent() == root;
    }

    /** Cheap pre-draw visibility transition: one cached check, no tab snapshot reflection. */
    private boolean applyVisibilityFrame() {
        ViewGroup root = asViewGroup(field(fragment, "T"));
        ViewGroup content = isRootView(fragment, root) ? asViewGroup(field(root, CONTENT_FIELD)) : null;
        if (content != null) {
            if (overlayMode && boundRoot == root && rail.getParent() == root) {
                if (!isVisible(fragment)) {
                    hiddenWhileMounted = true;
                } else if (hiddenWhileMounted) {
                    hiddenWhileMounted = false;
                    scheduleRefresh();
                }
                return true;
            }
            if (isVisible(fragment)) {
                mountRoot(root, content);
                if (shown != null) {
                    scheduleRefresh();
                }
                suppressDrawOnce = true;
                contentRoot.requestLayout();
                return false;
            }
            if (overlayMode && boundRoot != null && boundRoot.getParent() == null) {
                unbindCurrent();
            }
            return true;
        }
        if (overlayMode) {
            unbindCurrent();
        }
        boolean visible = isVisible(fragment);
        boolean rebound = false;
        if (!visible && (fragment == null || rail.getVisibility() == View.VISIBLE)) {
            Object found = findBrowserFragment();
            if (isBrowser(found)) {
                rebound = found != fragment;
                fragment = found;
                visible = isVisible(fragment);
            }
        }
        if (visible) {
            boolean wasVisible = rail.getVisibility() == View.VISIBLE;
            boolean geometryChanged = !wasVisible
                    || (!widthAnimating && appliedWidth != railWidth());
            rail.setVisibility(View.VISIBLE);
            if (geometryChanged) {
                applyWidth(railWidth());
            }
            if (geometryChanged || compactNavRestored) {
                syncCompactNav(fragment);
            }
            if (!wasVisible) {
                if (rebound) {
                    shown = null;
                }
                scheduleRefresh();
                suppressDrawOnce = true;
                contentRoot.requestLayout();
                return false;
            }
            return true;
        }
        if (rail.getVisibility() != View.GONE || appliedWidth != -1) {
            hideRail();
            suppressDrawOnce = true;
            contentRoot.requestLayout();
            return false;
        }
        return true;
    }

    private void syncCompactNav(Object browserFragment) {
        if (compactNavDisabled || stopped || !tickerRunning
                || rail.getVisibility() != View.VISIBLE || !isVisible(browserFragment)) {
            return;
        }
        try {
            if (compactNav == null) {
                compactNav = new CompactNav(activity, rail);
            }
            compactNavRestored = false;
            compactNav.sync(browserFragment);
        } catch (Throwable t) {
            Log.w(TAG, "compact nav sync failed");
            compactNavDisabled = true;
            restoreCompactNav();
        }
    }

    private void restoreCompactNav() {
        CompactNav nav = compactNav;
        if (nav == null || compactNavRestored) {
            return;
        }
        compactNavRestored = true;
        try {
            nav.restore();
        } catch (Throwable t) {
            Log.w(TAG, "compact nav restore failed");
        }
    }

    private void refreshIfVisible() {
        if (stopped || !tickerRunning) {
            return;
        }
        if (activity.isFinishing() || activity.isDestroyed()) {
            stop();
            return;
        }
        if (!isVisible(fragment)) {
            Object found = findBrowserFragment();
            if (isBrowser(found)) {
                fragment = found;
            }
        }
        ViewGroup root = asViewGroup(field(fragment, "T"));
        if (isRootView(fragment, root)) {
            if (!overlayMode || boundRoot != root || rail.getParent() != root) {
                applyVisibilityFrame();
                return;
            }
            if (!isVisible(fragment)) {
                hiddenWhileMounted = true;
                return;
            }
            hiddenWhileMounted = false;
        } else if (overlayMode) {
            unbindCurrent();
        }
        if (!isVisible(fragment)) {
            hideRail();
            return;
        }
        rail.setVisibility(View.VISIBLE);

        Object manager = field(fragment, "M0");
        Object controller = field(fragment, "o0");
        if (manager == null || controller == null) {
            hideRail();
            return;
        }

        int reportedCount = intValue(invokeQuiet(manager, "i", null), -1);
        List<?> tabs = asList(invokeQuiet(manager, "c", null));
        int count = tabs == null ? reportedCount : tabs.size();
        int active = intValue(invokeQuiet(manager, "l", null), -1);
        if (!loggedCount) {
            Log.d(TAG, "tabs=" + count);
            loggedCount = true;
        }
        List<String> titles = titlesOf(tabs);
        TabSnapshot current = TabSnapshot.capture(tabs, active, titles);

        if (TabSnapshot.changed(shown, current)) {
            shown = current;
            rail.update(titles, active);
        }
        if (!widthAnimating) {
            applyWidth(railWidth());
        }
        if (!widthAnimating) {
            syncCompactNav(fragment);
        }
        if (!loggedMounted) {
            Log.d(TAG, "rail mounted");
            loggedMounted = true;
        }
    }

    private void actOnIndex(String name, int index) {
        try {
            if (overlayMode && !isVisible(fragment)) {
                return;
            }
            TabSnapshot expected = shown;
            if (!confirmTabBatch(expected)) {
                return;
            }
            if (index < 0 || index >= expected.tabs.size()) {
                scheduleRefresh();
                return;
            }
            Object controller = field(fragment, "o0");
            if (controller == null) {
                scheduleRefresh();
                return;
            }
            invoke(controller, name, new Class<?>[] { int.class }, Integer.valueOf(index));
            scheduleRefresh();
        } catch (Throwable t) {
            Log.w(TAG, "native call failed: " + name);
            scheduleRefresh();
        }
    }

    private void callCreate() {
        try {
            if (overlayMode && !isVisible(fragment)) {
                return;
            }
            if (stopped || !tickerRunning || !isVisible(fragment)) {
                scheduleRefresh();
                return;
            }
            Object controller = field(fragment, "o0");
            if (controller == null) {
                scheduleRefresh();
                return;
            }
            invoke(controller, "g1", new Class<?>[] { String.class, boolean.class },
                    null, Boolean.TRUE);
            scheduleRefresh();
        } catch (Throwable t) {
            Log.w(TAG, "native create failed");
            scheduleRefresh();
        }
    }

    private boolean confirmTabBatch(TabSnapshot expected) {
        if (expected == null || stopped || !tickerRunning || !isVisible(fragment)) {
            scheduleRefresh();
            return false;
        }
        if (overlayMode && !isVisible(fragment)) {
            return false;
        }
        Object manager = field(fragment, "M0");
        if (manager == null) {
            scheduleRefresh();
            return false;
        }
        List<?> tabs = asList(invokeQuiet(manager, "c", null));
        if (!expected.sameTabBatch(tabs)) {
            scheduleRefresh();
            return false;
        }
        return true;
    }

    private static List<String> titlesOf(List<?> tabs) {
        List<String> titles = new ArrayList<String>();
        if (tabs == null) {
            return titles;
        }
        for (Object tab : tabs) {
            Object titleObj = invokeQuiet(tab, "getTitle", null);
            String title = titleObj == null ? "" : String.valueOf(titleObj);
            if (title.trim().length() == 0) {
                Object urlObj = invokeQuiet(tab, "getUrl", null);
                title = urlObj == null || String.valueOf(urlObj).trim().length() == 0
                        ? "主页" : String.valueOf(urlObj);
            }
            titles.add(title);
        }
        return titles;
    }

    private void applyWidth(int widthPx) {
        if (contentRoot == null || widthPx <= 0 || widthPx == appliedWidth) {
            return;
        }
        appliedWidth = widthPx;
        committedWidth = widthPx;
        if (overlayMode && boundContent != null) {
            ViewGroup.LayoutParams lp = boundContent.getLayoutParams();
            if (lp instanceof ViewGroup.MarginLayoutParams) {
                ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) lp;
                if (!baseMargin.containsKey(boundContent)) {
                    baseMargin.put(boundContent, Integer.valueOf(mlp.leftMargin));
                }
                mlp.leftMargin = baseMargin.get(boundContent).intValue() + widthPx;
                boundContent.setLayoutParams(mlp);
            }
            ViewGroup.LayoutParams rlp = rail.getLayoutParams();
            if (rlp != null) {
                rlp.width = widthPx;
                rail.setLayoutParams(rlp);
            }
            return;
        }
        for (int i = 0; i < contentRoot.getChildCount(); i++) {
            View child = contentRoot.getChildAt(i);
            if (child == rail) {
                continue;
            }
            ViewGroup.LayoutParams lp = child.getLayoutParams();
            if (!(lp instanceof ViewGroup.MarginLayoutParams)) {
                continue;
            }
            ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) lp;
            if (!baseMargin.containsKey(child)) {
                baseMargin.put(child, Integer.valueOf(mlp.leftMargin));
            }
            mlp.leftMargin = baseMargin.get(child).intValue() + widthPx;
            child.setLayoutParams(mlp);
        }
    }

    private void restoreMargins() {
        if (contentRoot == null) {
            return;
        }
        List<View> targets = new ArrayList<View>();
        if (overlayMode && boundContent != null) {
            targets.add(boundContent);
        } else {
            for (Map.Entry<View, Integer> entry : baseMargin.entrySet()) {
                targets.add(entry.getKey());
            }
        }
        for (View child : targets) {
            Integer base = baseMargin.get(child);
            ViewGroup.LayoutParams lp = child.getLayoutParams();
            if (base != null && lp instanceof ViewGroup.MarginLayoutParams) {
                ViewGroup.MarginLayoutParams mlp = (ViewGroup.MarginLayoutParams) lp;
                mlp.leftMargin = base.intValue();
                child.setLayoutParams(mlp);
            }
        }
        baseMargin.clear();
        appliedWidth = -1;
        committedWidth = -1;
    }

    private int railWidth() {
        return committedWidth > 0 ? committedWidth : rail.widthPx();
    }

    private Object findBrowserFragment() {
        Object direct = invokeQuiet(activity, "X", null);
        if (isBrowser(direct)) {
            return direct;
        }
        Object shellK = invokeQuiet(activity, "K", null);
        if (shellK != null) {
            Object found = invokeQuiet(shellK, "n0", new Class<?>[] { String.class },
                    BROWSER_CLASS);
            if (isBrowser(found)) {
                return found;
            }
        }
        if (!loggedMissing) {
            Log.w(TAG, "browser fragment not found");
            loggedMissing = true;
        }
        return null;
    }

    private static boolean isBrowser(Object value) {
        if (value == null) {
            return false;
        }
        String name = value.getClass().getName();
        return BROWSER_CLASS.equals(name) || name.startsWith(BROWSER_CLASS + "$");
    }

    private static boolean isVisible(Object fragment) {
        if (!isBrowser(fragment)) {
            return false;
        }
        Boolean visible = asBool(invokeQuiet(fragment, "o1", null));
        if (visible == null || !visible.booleanValue()) {
            return false;
        }
        Object view = field(fragment, "T");
        return view instanceof View && ((View) view).getVisibility() == View.VISIBLE;
    }

    private static Object invokeQuiet(Object target, String name, Class<?>[] types,
                                      Object... args) {
        try {
            return invoke(target, name, types, args);
        } catch (Throwable t) {
            return null;
        }
    }

    private static Object invoke(Object target, String name, Class<?>[] types,
                                 Object... args) throws Exception {
        if (target == null) {
            return null;
        }
        Class<?>[] wanted = types == null ? new Class<?>[0] : types;
        Object[] actual = args == null ? new Object[0] : args;
        Method method = findMethod(target.getClass(), name, wanted);
        if (method == null) {
            throw new NoSuchMethodException(name);
        }
        method.setAccessible(true);
        return method.invoke(target, actual);
    }

    private static Method findMethod(Class<?> type, String name, Class<?>[] wanted) {
        String key = signature(name, wanted);
        Map<String, Method> cache = cachedMethods(type);
        if (cache.containsKey(key)) {
            return cache.get(key);
        }
        Method found = scanMethod(type, name, wanted);
        cache.put(key, found);
        return found;
    }

    private static Method scanMethod(Class<?> type, String name, Class<?>[] wanted) {
        Class<?> cursor = type;
        while (cursor != null) {
            Method[] methods = cursor.getDeclaredMethods();
            for (Method method : methods) {
                if (!method.getName().equals(name) || !sameParameters(method.getParameterTypes(), wanted)) {
                    continue;
                }
                method.setAccessible(true);
                return method;
            }
            cursor = cursor.getSuperclass();
        }
        return null;
    }

    private static Object field(Object target, String name) {
        if (target == null) {
            return null;
        }
        Map<String, Field> cache = cachedFields(target.getClass());
        if (cache.containsKey(name)) {
            Field cached = cache.get(name);
            if (cached == null) {
                return null;
            }
            try {
                return cached.get(target);
            } catch (Throwable t) {
                return null;
            }
        }
        Class<?> cursor = target.getClass();
        while (cursor != null) {
            try {
                Field f = cursor.getDeclaredField(name);
                f.setAccessible(true);
                cache.put(name, f);
                return f.get(target);
            } catch (NoSuchFieldException e) {
                cursor = cursor.getSuperclass();
            } catch (Throwable t) {
                cache.put(name, null);
                return null;
            }
        }
        cache.put(name, null);
        return null;
    }

    private static Map<String, Method> cachedMethods(Class<?> type) {
        synchronized (METHOD_CACHE) {
            Map<String, Method> cache = METHOD_CACHE.get(type);
            if (cache == null) {
                cache = new HashMap<String, Method>();
                METHOD_CACHE.put(type, cache);
            }
            return cache;
        }
    }

    private static Map<String, Field> cachedFields(Class<?> type) {
        synchronized (FIELD_CACHE) {
            Map<String, Field> cache = FIELD_CACHE.get(type);
            if (cache == null) {
                cache = new HashMap<String, Field>();
                FIELD_CACHE.put(type, cache);
            }
            return cache;
        }
    }

    private static String signature(String name, Class<?>[] wanted) {
        StringBuilder sb = new StringBuilder(name).append('(');
        for (int i = 0; i < wanted.length; i++) {
            sb.append(wanted[i].getName()).append(';');
        }
        return sb.append(')').toString();
    }

    private static boolean sameParameters(Class<?>[] params, Class<?>[] wanted) {
        if (params.length != wanted.length) {
            return false;
        }
        for (int i = 0; i < params.length; i++) {
            if (!params[i].equals(wanted[i])) {
                return false;
            }
        }
        return true;
    }

    @SuppressWarnings("unchecked")
    private static List<?> asList(Object value) {
        return value instanceof List ? (List<?>) value : null;
    }

    private static int intValue(Object value, int fallback) {
        return value instanceof Integer ? ((Integer) value).intValue() : fallback;
    }

    private static Boolean asBool(Object value) {
        return value instanceof Boolean ? (Boolean) value : null;
    }
}
