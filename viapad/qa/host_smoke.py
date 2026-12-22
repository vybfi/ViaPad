# -*- coding: utf-8 -*-
"""Offline JVM smoke test for ViaPad's real TabHost control layer.

What is REAL (compiled straight from production source, never copied or edited):
  ViaPad/src/dev/viapad/TabHost.java
  ViaPad/src/dev/viapad/TabSnapshot.java

What is STUBBED (generated into a temp dir; plain JVM, no Android runtime):
  android.*            minimal Activity/Application/Handler/Looper/View/...
  dev.viapad.Rail      records update()/widthPx and exposes the real Actions handed to it
  dev.viapad.CompactNav records ctor/sync/restore calls and injects failures
  mark.via.Shell       activity whose X() returns the browser fragment
  mark.via.browser.d   fragment + fake M0 tab list + fake o0 controller (g1/U1/A0)

This verifies control flow, reflection wiring and Handler scheduling only. It is NOT a
device / emulator / UI rendering result. Run:  python ViaPad/qa/host_smoke.py [--keep]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE.parent / "src" / "dev" / "viapad"
TAB_HOST = PROD / "TabHost.java"
TAB_SNAPSHOT = PROD / "TabSnapshot.java"

STUBS = {}

STUBS["android/content/Context.java"] = """
package android.content;
public class Context {}
"""

STUBS["android/os/Bundle.java"] = """
package android.os;
public class Bundle {}
"""

STUBS["android/R.java"] = """
package android;
public final class R {
    public static final class id {
        public static final int content = 0x01020002;
    }
}
"""

STUBS["android/os/Looper.java"] = """
package android.os;
import java.util.Comparator;
import java.util.Iterator;
import java.util.PriorityQueue;
public final class Looper {
    private static final Looper MAIN = new Looper();
    private static final class Task {
        long due; long order; Runnable runnable;
    }
    private final PriorityQueue<Task> queue = new PriorityQueue<Task>(11, new Comparator<Task>() {
        @Override public int compare(Task a, Task b) {
            if (a.due != b.due) return a.due < b.due ? -1 : 1;
            return a.order < b.order ? -1 : (a.order == b.order ? 0 : 1);
        }
    });
    private long now;
    private long seq;
    private Looper() {}
    public static Looper getMainLooper() { return MAIN; }
    void schedule(Runnable r, long delay) {
        if (r == null) throw new IllegalArgumentException("runnable == null");
        synchronized (queue) {
            Task t = new Task();
            t.due = now + Math.max(0L, delay);
            t.order = seq++;
            t.runnable = r;
            queue.add(t);
        }
    }
    void remove(Runnable r) {
        synchronized (queue) {
            Iterator<Task> it = queue.iterator();
            while (it.hasNext()) {
                if (it.next().runnable == r) it.remove();
            }
        }
    }
    private void drain(long upTo) {
        while (true) {
            Task t;
            synchronized (queue) {
                t = queue.peek();
                if (t == null || t.due > upTo) return;
                queue.poll();
            }
            t.runnable.run();
        }
    }
    public static int pendingCount() {
        synchronized (MAIN.queue) { return MAIN.queue.size(); }
    }
    public static long clock() { return MAIN.now; }
    public static void runDue() { MAIN.drain(MAIN.now); }
    public static void advance(long ms) {
        if (ms < 0) throw new IllegalArgumentException("negative advance");
        MAIN.now += ms;
        MAIN.drain(MAIN.now);
    }
}
"""

STUBS["android/os/Handler.java"] = """
package android.os;
public class Handler {
    private final Looper looper;
    public Handler(Looper looper) {
        if (looper == null) throw new NullPointerException("looper");
        this.looper = looper;
    }
    public boolean post(Runnable r) { looper.schedule(r, 0L); return true; }
    public boolean postDelayed(Runnable r, long delayMillis) { looper.schedule(r, delayMillis); return true; }
    public void removeCallbacks(Runnable r) { looper.remove(r); }
}
"""

STUBS["android/util/Log.java"] = """
package android.util;
public final class Log {
    public static int d(String tag, String msg) { return 0; }
    public static int i(String tag, String msg) { return 0; }
    public static int w(String tag, String msg) { return 0; }
    public static int w(String tag, String msg, Throwable t) { return 0; }
    public static int e(String tag, String msg) { return 0; }
    public static int e(String tag, String msg, Throwable t) { return 0; }
}
"""

STUBS["android/app/Application.java"] = """
package android.app;
import java.util.ArrayList;
import java.util.List;
public class Application {
    public interface ActivityLifecycleCallbacks {
        void onActivityCreated(Activity activity, android.os.Bundle savedInstanceState);
        void onActivityStarted(Activity activity);
        void onActivityResumed(Activity activity);
        void onActivityPaused(Activity activity);
        void onActivityStopped(Activity activity);
        void onActivitySaveInstanceState(Activity activity, android.os.Bundle outState);
        void onActivityDestroyed(Activity activity);
    }
    private final List<ActivityLifecycleCallbacks> callbacks = new ArrayList<ActivityLifecycleCallbacks>();
    public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks cb) {
        if (cb != null && !callbacks.contains(cb)) callbacks.add(cb);
    }
    public void unregisterActivityLifecycleCallbacks(ActivityLifecycleCallbacks cb) {
        callbacks.remove(cb);
    }
    public int callbackCount() { return callbacks.size(); }
    private List<ActivityLifecycleCallbacks> snapshot() {
        return new ArrayList<ActivityLifecycleCallbacks>(callbacks);
    }
    public void dispatchCreated(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityCreated(a, new android.os.Bundle());
    }
    public void dispatchStarted(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityStarted(a);
    }
    public void dispatchResumed(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityResumed(a);
    }
    public void dispatchPaused(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityPaused(a);
    }
    public void dispatchStopped(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityStopped(a);
    }
    public void dispatchDestroyed(Activity a) {
        for (ActivityLifecycleCallbacks cb : snapshot()) cb.onActivityDestroyed(a);
    }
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
    public android.view.ViewGroup findViewById(int id) {
        return id == android.R.id.content ? contentView : null;
    }
    public boolean isFinishing() { return finishing; }
    public boolean isDestroyed() { return destroyed; }
}
"""

STUBS["android/view/Gravity.java"] = """
package android.view;
public final class Gravity {
    public static final int START = 0x00800003;
    public static final int CENTER_VERTICAL = 0x10;
    public static final int CENTER = 0x11;
}
"""

STUBS["android/view/ViewParent.java"] = """
package android.view;
public interface ViewParent {}
"""

STUBS["android/view/ViewTreeObserver.java"] = """
package android.view;
import java.util.ArrayList;
import java.util.List;
public class ViewTreeObserver {
    public interface OnPreDrawListener { boolean onPreDraw(); }
    private static final List<ViewTreeObserver> ACTIVE = new ArrayList<ViewTreeObserver>();
    private final List<OnPreDrawListener> listeners = new ArrayList<OnPreDrawListener>();
    public int requestLayoutCount;
    public void addOnPreDrawListener(OnPreDrawListener l) {
        if (l != null && !listeners.contains(l)) {
            listeners.add(l);
            ACTIVE.add(this);
        }
    }
    public void removeOnPreDrawListener(OnPreDrawListener l) {
        if (listeners.remove(l) && listeners.isEmpty()) ACTIVE.remove(this);
    }
    public int listenerCount() { return listeners.size(); }
    public boolean firePreDraw() {
        boolean draw = true;
        for (OnPreDrawListener l : new ArrayList<OnPreDrawListener>(listeners)) {
            if (!l.onPreDraw()) draw = false;
        }
        return draw;
    }
    public static int activeCount() { return ACTIVE.size(); }
    public static boolean fireAllPreDraw() {
        boolean draw = true;
        for (ViewTreeObserver v : new ArrayList<ViewTreeObserver>(ACTIVE)) {
            if (!v.firePreDraw()) draw = false;
        }
        return draw;
    }
}
"""

STUBS["android/view/WindowInsets.java"] = """
package android.view;
public class WindowInsets {
    private final int left, top, right, bottom;
    public WindowInsets() { this(0, 0, 0, 0); }
    public WindowInsets(int l, int t, int r, int b) { left = l; top = t; right = r; bottom = b; }
    public int getSystemWindowInsetLeft() { return left; }
    public int getSystemWindowInsetTop() { return top; }
    public int getSystemWindowInsetRight() { return right; }
    public int getSystemWindowInsetBottom() { return bottom; }
}
"""

STUBS["android/view/View.java"] = """
package android.view;
import android.content.Context;
public class View {
    public static final int VISIBLE = 0;
    public static final int INVISIBLE = 4;
    public static final int GONE = 8;
    private int visibility = VISIBLE;
    ViewParent mParent;
    private ViewGroup.LayoutParams mLayoutParams;
    private OnApplyWindowInsetsListener insetsListener;
    private final ViewTreeObserver observer = new ViewTreeObserver();
    public int paddingLeft, paddingTop, paddingRight, paddingBottom;
    public int requestApplyInsetsCount;
    private int mId = -1;
    public View() {}
    public View(Context c) {}
    public int getId() { return mId; }
    public void setVisibility(int v) { visibility = v; }
    public int getVisibility() { return visibility; }
    public boolean isShown() { return visibility == VISIBLE; }
    public ViewParent getParent() { return mParent; }
    public OnApplyWindowInsetsListener getOnApplyWindowInsetsListener() { return insetsListener; }
    public ViewGroup.LayoutParams getLayoutParams() { return mLayoutParams; }
    public void setLayoutParams(ViewGroup.LayoutParams lp) { mLayoutParams = lp; }
    public void setPadding(int l, int t, int r, int b) {
        paddingLeft = l; paddingTop = t; paddingRight = r; paddingBottom = b;
    }
    public void setOnApplyWindowInsetsListener(OnApplyWindowInsetsListener l) { insetsListener = l; }
    public ViewTreeObserver getViewTreeObserver() { return observer; }
    public void requestLayout() { observer.requestLayoutCount++; }
    public void requestApplyInsets() { requestApplyInsetsCount++; }
    /** Stub-only helper: fire the stored listener the way the framework would. */
    public boolean firePreDraw() { return observer.firePreDraw(); }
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
        public int width;
        public int height;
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
    public int getChildCount() { return children.size(); }
    public View getChildAt(int index) { return children.get(index); }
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

STUBS["android/widget/RelativeLayout.java"] = """
package android.widget;
import android.content.Context;
import android.view.ViewGroup;
public class RelativeLayout extends ViewGroup {
    public static class LayoutParams extends ViewGroup.MarginLayoutParams {
        public LayoutParams(int w, int h) { super(w, h); }
        public LayoutParams(ViewGroup.LayoutParams source) { super(source); }
    }
    public RelativeLayout() { super(); }
    public RelativeLayout(Context c) { super(c); }
}
"""

STUBS["defpackage/lr.java"] = """
package defpackage;
import android.content.Context;
import android.view.View;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.RelativeLayout;
/** True Via browser root: background t, main content c, optional topmost rail. */
public class lr extends FrameLayout {
    public RelativeLayout c;
    public View t;
    public lr(Context ctx) {
        super(ctx);
        t = new View(ctx);
        addView(t, new FrameLayout.LayoutParams(-1, -1));
        c = new RelativeLayout(ctx);
        c.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                return insets;
            }
        });
        addView(c, new FrameLayout.LayoutParams(-1, -1));
    }
}
"""

STUBS["mark/via/Shell.java"] = """
package mark.via;
public class Shell extends android.app.Activity {
    public Object browser;
    public Object X() { return browser; }
}
"""

STUBS["mark/via/browser/d.java"] = """
package mark.via.browser;
import defpackage.lr;
import android.view.View;
import java.util.ArrayList;
import java.util.List;
public class d {
    public Object M0;
    public Object o0;
    public View T;
    public lr q0;
    public boolean visibleFlag = true;
    public boolean o1() { return visibleFlag; }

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
        public void g1(String url, boolean z) {
            calls.add("g1(" + url + "," + z + ")");
            manager.tabs.add(new Tab("新标签", url == null ? "about:blank" : url));
            manager.activeIndex = manager.tabs.size() - 1;
        }
        public void U1(int index) {
            calls.add("U1(" + index + ")");
            if (index >= 0 && index < manager.tabs.size()) manager.activeIndex = index;
        }
        public void A0(int index) {
            calls.add("A0(" + index + ")");
            if (index < 0 || index >= manager.tabs.size()) return;
            manager.tabs.remove(index);
            if (manager.tabs.isEmpty()) { manager.activeIndex = -1; return; }
            if (index < manager.activeIndex) manager.activeIndex--;
            if (manager.activeIndex >= manager.tabs.size()) manager.activeIndex = manager.tabs.size() - 1;
        }
    }
}
"""

STUBS["dev/viapad/Rail.java"] = """
package dev.viapad;
import android.app.Activity;
import android.view.View;
import java.util.ArrayList;
import java.util.List;
/** Stub stand-in with the same surface TabHost uses; records what the host pushes. */
public final class Rail extends View {
    public interface Actions {
        void select(int index);
        void close(int index);
        void create();
        void resize(int widthPx);
    }
    public final Actions actions;
    private int widthPx = 196;
    private boolean collapsed = false;
    public int updateCount = 0;
    public List<String> lastTitles = new ArrayList<String>();
    public int lastActive = -1;
    public Rail(Activity a, Actions actions) { super(a); this.actions = actions; }
    public int widthPx() { return widthPx; }
    /** Stub-only helper: intermediate width during a Rail animation/drag (no Actions.resize). */
    public void setAnimatingWidth(int value) { widthPx = value; }
    /** Stub-only helper: final width followed by the single Actions.resize callback. */
    public void setFinalWidth(int value) { widthPx = value; actions.resize(value); }
    public void update(List<String> titles, int activeIndex) {
        updateCount++;
        lastTitles = titles == null ? new ArrayList<String>() : new ArrayList<String>(titles);
        lastActive = activeIndex;
    }
    /** Mimics stock Rail.setCollapsed: width changes first, then Actions.resize(target). */
    public void setCollapsed(boolean value) {
        if (collapsed == value) return;
        collapsed = value;
        int target = collapsed ? 60 : 196;
        widthPx = target;
        actions.resize(target);
    }
}
"""

STUBS["dev/viapad/CompactNav.java"] = """
package dev.viapad;
import android.app.Activity;
import java.util.ArrayList;
import java.util.List;
/** Minimal stub: records association calls and injects failures. */
public final class CompactNav {
    public static final List<String> calls = new ArrayList<String>();
    public static boolean failCtor;
    public static boolean failSync;
    public static boolean failRestore;
    public final Rail rail;
    public CompactNav(Activity a, Rail rail) {
        if (failCtor) throw new IllegalStateException("compact nav ctor");
        this.rail = rail;
        calls.add("ctor@" + rail.widthPx());
    }
    public void sync(Object browserFragment) {
        calls.add("sync(" + (browserFragment == null ? "null" : browserFragment.getClass().getSimpleName())
                + "@" + rail.widthPx() + ")");
        if (failSync) throw new IllegalStateException("compact nav sync");
    }
    public void restore() {
        calls.add("restore@" + rail.widthPx());
        if (failRestore) throw new IllegalStateException("compact nav restore");
    }
    public static void reset() {
        calls.clear();
        failCtor = false;
        failSync = false;
        failRestore = false;
    }
    public static int countOf(String event) {
        int n = 0;
        for (String c : calls) {
            if (c.startsWith(event)) n++;
        }
        return n;
    }
}
"""

TEST_JAVA = r"""
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.os.Looper;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.RelativeLayout;
import dev.viapad.CompactNav;
import dev.viapad.Rail;
import dev.viapad.TabHost;
import defpackage.lr;
import mark.via.Shell;
import mark.via.browser.d;
import java.util.Arrays;

public class HostSmoke {
    static int passed = 0;
    static int failed = 0;

    static void check(boolean cond, String name) {
        if (cond) { passed++; System.out.println("[PASS] " + name); }
        else { failed++; System.out.println("[FAIL] " + name); }
    }

    static int margin(FrameLayout page) { return ((FrameLayout.LayoutParams) page.getLayoutParams()).leftMargin; }
    static void setMargin(FrameLayout page, int m) {
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) page.getLayoutParams();
        lp.leftMargin = m;
        page.setLayoutParams(lp);
    }

    public static void main(String[] args) {
        CompactNav.reset();
        Shell shell = new Shell();
        FrameLayout content = new FrameLayout();
        shell.contentView = content;

        FrameLayout page = new FrameLayout();
        FrameLayout.LayoutParams pageLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        pageLp.leftMargin = 11;
        content.addView(page, pageLp);

        d browser = new d();
        d.Manager mgr = new d.Manager();
        d.Controller ctl = new d.Controller(mgr);
        mgr.tabs.add(new d.Tab("新闻", "https://news.example"));
        mgr.tabs.add(new d.Tab("", "https://fallback.example"));
        mgr.tabs.add(new d.Tab(null, ""));
        mgr.activeIndex = 0;
        browser.M0 = mgr;
        browser.o0 = ctl;
        browser.T = new FrameLayout();
        browser.T.setVisibility(View.VISIBLE);
        shell.browser = browser;

        // ---- install
        TabHost.install(shell);
        check(content.getChildCount() == 2 && content.getChildAt(0) instanceof Rail,
                "install attaches rail at content index 0");
        Rail rail = (Rail) content.getChildAt(0);
        check(rail.getVisibility() == View.GONE, "rail hidden before first tick");
        check(Looper.pendingCount() == 1, "install posts initial ticker");
        check(shell.getApplication().callbackCount() == 1, "lifecycle callbacks registered once");
        check(margin(page) == 11, "page margin untouched before first tick");
        check(CompactNav.calls.isEmpty(), "install does not call CompactNav before rail is visible");

        TabHost.install(shell);
        check(content.getChildCount() == 2 && Looper.pendingCount() == 1,
                "second install for same activity is idempotent");

        rail.callApplyWindowInsets(new WindowInsets(1, 2, 3, 4));
        check(rail.paddingLeft == 1 && rail.paddingTop == 2
                        && rail.paddingRight == 3 && rail.paddingBottom == 4,
                "window insets forwarded to rail padding");

        // ---- first tick: titles, active, margin
        Looper.runDue();
        check(rail.getVisibility() == View.VISIBLE, "rail visible after first tick");
        check(rail.updateCount == 1, "first tick pushes exactly one Rail.update");
        check(rail.lastTitles.equals(Arrays.asList("新闻", "https://fallback.example", "主页")),
                "titles: title, url fallback, default label");
        check(rail.lastActive == 0, "active index 0 synced");
        check(margin(page) == 11 + 196, "page margin = base + rail width");
        check(Looper.pendingCount() == 1, "ticker reschedules itself once after running");
        check(CompactNav.countOf("ctor@196") == 1 && CompactNav.countOf("sync(d@196)") == 1
                        && CompactNav.calls.indexOf("ctor@196") < CompactNav.calls.indexOf("sync(d@196)"),
                "visible rail syncs browser fragment after width update");

        // ---- quiet tick
        int syncsBeforeQuiet = CompactNav.countOf("sync(d@196)");
        Looper.advance(500);
        check(rail.updateCount == 1, "unchanged snapshot does not call Rail.update");
        check(margin(page) == 207, "margin stable when unchanged");
        check(CompactNav.countOf("sync(d@196)") == syncsBeforeQuiet + 1,
                "settled rail still calls CompactNav.sync every 500ms");

        // ---- changed titles + active
        mgr.tabs.get(0).title = "更新";
        mgr.activeIndex = 2;
        Looper.advance(500);
        check(rail.updateCount == 2 && rail.lastActive == 2 && "更新".equals(rail.lastTitles.get(0)),
                "title and active changes propagate on next tick");

        // ---- create: host schedules an immediate refresh (no 500ms wait)
        rail.actions.create();
        check(ctl.calls.size() == 1 && ctl.calls.get(0).equals("g1(null,true)"),
                "create -> controller.g1(null,true)");
        check(rail.updateCount == 2, "create refresh waits for posted runnable");
        check(Looper.pendingCount() == 1, "create leaves exactly one runnable (immediate)");
        long t0 = Looper.clock();
        Looper.runDue();
        check(rail.updateCount == 3 && rail.lastTitles.size() == 4 && rail.lastActive == 3,
                "create refreshes rail immediately");
        check(Looper.clock() == t0, "immediate drain did not advance clock");
        check(Looper.pendingCount() == 1, "create refresh leaves one delayed successor");

        // ---- select
        rail.actions.select(1);
        check(ctl.calls.size() == 2 && ctl.calls.get(1).equals("U1(1)"),
                "select(1) -> controller.U1(1)");
        Looper.runDue();
        check(rail.updateCount == 4 && rail.lastActive == 1, "select refreshes rail immediately");

        // ---- close
        rail.actions.close(0);
        check(ctl.calls.size() == 3 && ctl.calls.get(2).equals("A0(0)"),
                "close(0) -> controller.A0(0)");
        Looper.runDue();
        check(rail.updateCount == 5 && rail.lastTitles.size() == 3 && rail.lastActive == 0,
                "close refreshes remaining tabs and adjusted active index");

        // ---- stale snapshot: external add then close(old index)
        int callsBefore = ctl.calls.size();
        mgr.tabs.add(new d.Tab("外部", "https://ext.example"));
        mgr.activeIndex = 3;
        rail.actions.close(2);
        check(ctl.calls.size() == callsBefore, "stale snapshot blocks close after external add");
        Looper.runDue();
        check(rail.updateCount == 6 && rail.lastTitles.size() == 4 && rail.lastActive == 3,
                "blocked action refreshes rail to actual state");

        // ---- out of range
        rail.actions.select(9);
        check(ctl.calls.size() == callsBefore, "out-of-range select makes no native call");
        Looper.runDue();
        rail.actions.close(-1);
        check(ctl.calls.size() == callsBefore, "negative close makes no native call");
        Looper.runDue();
        check(rail.updateCount == 6 && Looper.pendingCount() == 1,
                "out-of-range actions only refresh, no native call");

        // ---- same strings but replaced tab object: identity gate must block
        d.Tab old = mgr.tabs.get(1);
        mgr.tabs.set(1, new d.Tab(old.title, old.url));
        rail.actions.close(1);
        check(ctl.calls.size() == callsBefore, "identity swap with identical titles blocks close");
        Looper.runDue();
        check(rail.updateCount == 7 && rail.lastTitles.size() == 4,
                "identity change refreshes snapshot and rail");

        Looper.advance(500);
        check(rail.updateCount == 7 && Looper.pendingCount() == 1,
                "tick after identity refresh is quiet and reschedules once");

        // ---- title-only change keeps index valid and still acts
        rail.setCollapsed(true);
        rail.setCollapsed(false);
        mgr.tabs.get(0).title = "题名更新";
        Looper.advance(500);
        check(rail.updateCount == 8 && rail.lastActive == 3
                        && "题名更新".equals(rail.lastTitles.get(0)),
                "title update on an existing tab refreshes rail");
        check(Looper.pendingCount() == 1,
                "immediate refresh keeps single delayed successor");


        // ---- width collapse / expand via Actions.resize
        int syncs60Before = CompactNav.countOf("sync(d@60)");
        rail.setCollapsed(true);
        check(rail.widthPx() == 60 && margin(page) == 11 + 60,
                "collapse resize callback moves page margin");
        check(CompactNav.countOf("sync(d@60)") == syncs60Before + 1,
                "collapse syncs CompactNav with updated width");
        Looper.advance(500);
        check(margin(page) == 71, "collapsed margin holds across tick without drift");
        int syncs196Before = CompactNav.countOf("sync(d@196)");
        rail.setCollapsed(false);
        check(rail.widthPx() == 196 && margin(page) == 11 + 196,
                "expand restores base + expanded width");
        check(CompactNav.countOf("sync(d@196)") == syncs196Before + 1,
                "expand syncs CompactNav with restored width");
        rail.setCollapsed(true);
        rail.setCollapsed(false);
        check(margin(page) == 207, "repeated collapse/expand does not accumulate margins");

        // ---- hide and restore
        int restoresBeforeHide = CompactNav.countOf("restore@");
        int syncsBeforeHide = CompactNav.countOf("sync(");
        browser.T.setVisibility(View.GONE);
        Looper.advance(500);
        check(rail.getVisibility() == View.GONE && margin(page) == 11,
                "invisible fragment hides rail and restores original margin");
        check(CompactNav.countOf("restore@") == restoresBeforeHide + 1
                        && CompactNav.countOf("sync(") == syncsBeforeHide,
                "hiding rail restores CompactNav once and stops syncing");
        browser.T.setVisibility(View.VISIBLE);
        browser.visibleFlag = false;
        Looper.advance(500);
        check(rail.getVisibility() == View.GONE && margin(page) == 11,
                "fragment reporting not visible keeps rail hidden");
        check(CompactNav.countOf("restore@") == restoresBeforeHide + 1
                        && CompactNav.countOf("sync(") == syncsBeforeHide,
                "non-visible fragment neither syncs nor repeats restore");
        browser.visibleFlag = true;
        int syncs196BeforeReshow = CompactNav.countOf("sync(d@196)");
        Looper.advance(500);
        check(rail.getVisibility() == View.VISIBLE && margin(page) == 207,
                "visible again re-shows rail and reapplies margin");
        check(CompactNav.countOf("sync(d@196)") == syncs196BeforeReshow + 1,
                "visible again resyncs CompactNav after width is applied");
        int afterReshow = rail.updateCount;
        int syncsBeforeReshowQuiet = CompactNav.countOf("sync(");
        Looper.advance(500);
        check(rail.updateCount == afterReshow, "no redundant update once re-show is settled");
        check(CompactNav.countOf("sync(") == syncsBeforeReshowQuiet + 1,
                "visible rail calls CompactNav.sync on every 500ms tick");

        // ---- pause / resume
        int restoresBeforePause = CompactNav.countOf("restore@");
        int syncsBeforePause = CompactNav.countOf("sync(");
        shell.getApplication().dispatchPaused(shell);
        check(Looper.pendingCount() == 0, "pause removes pending ticker");
        check(CompactNav.countOf("restore@") == restoresBeforePause
                        && rail.getVisibility() == View.VISIBLE && margin(page) == 207,
                "pause stops only the ticker and keeps navigation and geometry");
        mgr.activeIndex = 1;
        int beforePauseChange = rail.updateCount;
        Looper.advance(1000);
        check(rail.updateCount == beforePauseChange, "no polling while paused");
        check(CompactNav.countOf("sync(") == syncsBeforePause, "paused activity does not sync CompactNav");
        shell.getApplication().dispatchResumed(shell);
        check(Looper.pendingCount() == 1, "resume reposts ticker once");
        int syncsBeforeResume = CompactNav.countOf("sync(");
        Looper.runDue();
        check(rail.updateCount == beforePauseChange + 1 && rail.lastActive == 1,
                "resumed ticker picks up the change");
        check(CompactNav.countOf("sync(") == syncsBeforeResume + 1,
                "resumed ticker keeps the mounted CompactNav synced");
        check(Looper.pendingCount() == 1, "resumed ticker keeps one delayed successor");

        // ---- stop / start
        int restoresBeforeStop = CompactNav.countOf("restore@");
        shell.getApplication().dispatchStopped(shell);
        check(Looper.pendingCount() == 0, "stop removes pending ticker");
        check(CompactNav.countOf("restore@") == restoresBeforeStop
                        && rail.getVisibility() == View.VISIBLE && margin(page) == 207,
                "stop stops only the ticker and keeps navigation and geometry");
        mgr.activeIndex = 2;
        int beforeStartChange = rail.updateCount;
        Looper.advance(1000);
        check(rail.updateCount == beforeStartChange, "no polling while stopped");
        shell.getApplication().dispatchStarted(shell);
        check(Looper.pendingCount() == 1, "start reposts ticker once");
        int syncsBeforeStart = CompactNav.countOf("sync(");
        Looper.runDue();
        check(rail.updateCount == beforeStartChange + 1 && rail.lastActive == 2,
                "started ticker refreshes the change");
        check(CompactNav.countOf("sync(") == syncsBeforeStart + 1,
                "started ticker resyncs CompactNav");
        check(Looper.pendingCount() == 1, "started ticker does not double-schedule");

        // ---- destroy
        int restoresBeforeDestroy = CompactNav.countOf("restore@");
        int syncsBeforeDestroy = CompactNav.countOf("sync(");
        shell.getApplication().dispatchDestroyed(shell);
        check(Looper.pendingCount() == 0, "destroy removes ticker");
        check(content.getChildCount() == 1 && content.getChildAt(0) == page,
                "destroy detaches rail from content");
        check(margin(page) == 11, "destroy restores original page margin");
        check(shell.getApplication().callbackCount() == 0, "destroy unregisters lifecycle callbacks");
        check(CompactNav.countOf("restore@") == restoresBeforeDestroy + 1,
                "destroy restores CompactNav before detaching rail");
        int afterDestroy = rail.updateCount;
        mgr.activeIndex = 0;
        Looper.advance(2000);
        check(rail.updateCount == afterDestroy && content.getChildCount() == 1,
                "no work or re-attach after destroy");
        check(CompactNav.countOf("sync(") == syncsBeforeDestroy
                        && CompactNav.countOf("restore@") == restoresBeforeDestroy + 1,
                "no CompactNav work after destroy");

        // ---- clean reinstall after stop
        CompactNav.reset();
        TabHost.install(shell);
        check(content.getChildCount() == 2 && content.getChildAt(0) instanceof Rail
                        && content.getChildAt(0) != rail,
                "install after destroy creates a fresh rail");
        Rail fresh = (Rail) content.getChildAt(0);
        check(Looper.pendingCount() == 1, "reinstall posts one ticker");
        Looper.runDue();
        check(fresh.getVisibility() == View.VISIBLE && fresh.lastActive == 0
                        && margin(page) == 207,
                "reinstalled rail mounts, syncs active index and applies margin");
        check(CompactNav.countOf("ctor@196") == 1 && CompactNav.countOf("sync(d@196)") == 1,
                "reinstall creates a fresh CompactNav association");

        // ---- CompactNav sync failure: fallback keeps native navigation and rail alive
        CompactNav.failSync = true;
        int syncsBeforeFail = CompactNav.countOf("sync(");
        int restoresBeforeFail = CompactNav.countOf("restore@");
        int updatesBeforeFail = fresh.updateCount;
        Looper.advance(500);
        check(CompactNav.countOf("sync(") == syncsBeforeFail + 1
                        && CompactNav.countOf("restore@") == restoresBeforeFail + 1,
                "sync failure triggers one restore fallback");
        check(fresh.getVisibility() == View.VISIBLE && margin(page) == 207
                        && fresh.updateCount == updatesBeforeFail,
                "sync failure keeps rail visible and native navigation intact");
        check(Looper.pendingCount() == 1, "sync failure keeps ticker alive");
        Looper.advance(1000);
        check(CompactNav.countOf("sync(") == syncsBeforeFail + 1,
                "compact nav stays disabled after sync failure");
        check(fresh.getVisibility() == View.VISIBLE && margin(page) == 207,
                "rail keeps working after compact nav failure");
        CompactNav.failSync = false;

        // ---- CompactNav restore failure must not break rail cleanup
        CompactNav.failRestore = true;
        int restoresBeforeFailedRestore = CompactNav.countOf("restore@");
        browser.T.setVisibility(View.GONE);
        Looper.advance(500);
        check(fresh.getVisibility() == View.GONE && margin(page) == 11
                        && CompactNav.countOf("restore@") == restoresBeforeFailedRestore,
                "restore exception still allows rail hide and margin restore");
        browser.T.setVisibility(View.VISIBLE);
        Looper.advance(500);
        CompactNav.failRestore = false;

        // ---- CompactNav constructor failure and final cleanup
        CompactNav.reset();
        CompactNav.failCtor = true;
        shell.getApplication().dispatchDestroyed(shell);
        check(Looper.pendingCount() == 0 && content.getChildCount() == 1
                        && margin(page) == 11,
                "destroy after compact nav failure cleans up ticker, rail and margins");
        TabHost.install(shell);
        Looper.runDue();
        Rail ctorFailRail = (Rail) content.getChildAt(0);
        check(ctorFailRail.getVisibility() == View.VISIBLE && margin(page) == 207
                        && ctorFailRail.lastActive == 0,
                "CompactNav constructor failure keeps rail functional");
        check(CompactNav.calls.isEmpty(), "CompactNav constructor failure disables association");
        Looper.advance(500);
        check(CompactNav.calls.isEmpty() && margin(page) == 207,
                "constructor failure does not retry or break rail on later ticks");
        CompactNav.failCtor = false;
        shell.getApplication().dispatchDestroyed(shell);
        check(Looper.pendingCount() == 0 && content.getChildCount() == 1
                        && margin(page) == 11 && shell.getApplication().callbackCount() == 0,
                "final cleanup removes ticker, rail, margin and lifecycle callbacks");
        check(ViewTreeObserver.activeCount() == 0, "destroy removes the pre-draw listener");

        // ---- first sync failure after a restore must still trigger restore fallback
        CompactNav.reset();
        TabHost.install(shell);
        Looper.runDue();
        Rail restoredFailRail = (Rail) content.getChildAt(0);
        check(CompactNav.countOf("sync(d@196)") == 1,
                "fresh association syncs before hide");
        browser.T.setVisibility(View.GONE);
        Looper.advance(500);
        check(restoredFailRail.getVisibility() == View.GONE
                        && CompactNav.countOf("restore@") == 1,
                "hide restores CompactNav");
        CompactNav.failSync = true;
        browser.T.setVisibility(View.VISIBLE);
        Looper.advance(500);
        check(CompactNav.countOf("sync(d@196)") == 2
                        && CompactNav.countOf("restore@") == 2,
                "first sync failure after restore still calls restore fallback");
        check(restoredFailRail.getVisibility() == View.VISIBLE && margin(page) == 207,
                "rail remains functional after first sync failure following restore");
        CompactNav.failSync = false;
        shell.getApplication().dispatchDestroyed(shell);
        check(Looper.pendingCount() == 0 && content.getChildCount() == 1
                        && margin(page) == 11 && shell.getApplication().callbackCount() == 0,
                "cleanup after restore-then-failure removes ticker, rail, margin and callbacks");

        // ---- pre-draw visibility transition: same-frame restore, single suppressed draw
        CompactNav.reset();
        Shell shell2 = new Shell();
        FrameLayout content2 = new FrameLayout();
        shell2.contentView = content2;
        FrameLayout page2 = new FrameLayout();
        FrameLayout.LayoutParams page2Lp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        page2Lp.leftMargin = 13;
        content2.addView(page2, page2Lp);
        d browser2 = new d();
        d.Manager mgr2 = new d.Manager();
        mgr2.tabs.add(new d.Tab("首页", "https://start.example"));
        browser2.M0 = mgr2;
        browser2.o0 = new d.Controller(mgr2);
        browser2.T = new FrameLayout();
        shell2.browser = browser2;
        TabHost.install(shell2);
        check(ViewTreeObserver.activeCount() == 1, "install attaches one pre-draw listener");
        check(content2.getViewTreeObserver().listenerCount() == 1,
                "pre-draw listener belongs to the activity content root");

        int syncsBeforePreDraw = CompactNav.countOf("sync(");
        check(!content2.firePreDraw(), "first visible pre-draw suppresses one stale frame");
        Rail rail2 = (Rail) content2.getChildAt(0);
        check(rail2.getVisibility() == View.VISIBLE && margin(page2) == 13 + 196
                        && CompactNav.countOf("sync(") == syncsBeforePreDraw + 1,
                "pre-draw restores rail, page margin and CompactNav together");
        check(content2.getViewTreeObserver().requestLayoutCount == 1,
                "suppressed frame requests exactly one re-layout");
        check(content2.firePreDraw(), "next pre-draw is allowed without extra suppression");
        check(content2.getViewTreeObserver().requestLayoutCount == 1
                        && CompactNav.countOf("sync(") == syncsBeforePreDraw + 1,
                "steady frame does not re-layout or re-sync from pre-draw alone");

        int restoresBeforeHide2 = CompactNav.countOf("restore@");
        browser2.T.setVisibility(View.GONE);
        check(!content2.firePreDraw(), "hidden fragment pre-draw suppresses one stale frame");
        check(rail2.getVisibility() == View.GONE && margin(page2) == 13
                        && CompactNav.countOf("restore@") == restoresBeforeHide2 + 1
                        && content2.getViewTreeObserver().requestLayoutCount == 2,
                "hidden fragment removes rail, margin and CompactNav before draw");
        check(content2.firePreDraw(), "steady hidden frame draws normally");
        check(CompactNav.countOf("restore@") == restoresBeforeHide2 + 1,
                "steady hidden frame does not repeat restore");

        browser2.T.setVisibility(View.VISIBLE);
        browser2.visibleFlag = false;
        check(content2.firePreDraw(), "non-visible fragment while rail hidden needs no suppression");
        check(rail2.getVisibility() == View.GONE && margin(page2) == 13,
                "non-visible fragment stays unobtrusive");
        check(content2.firePreDraw(), "next non-visible frame draws normally");

        browser2.visibleFlag = true;
        int syncsBeforeReshow2 = CompactNav.countOf("sync(");
        check(!content2.firePreDraw(), "return to browser pre-draw suppresses one stale frame");
        check(rail2.getVisibility() == View.VISIBLE && margin(page2) == 13 + 196
                        && CompactNav.countOf("sync(") == syncsBeforeReshow2 + 1,
                "return to browser restores rail, margin and CompactNav in one transition");
        check(content2.firePreDraw(), "post-return frame draws normally");

        // ---- pause/resume keeps normal browsing geometry; no reset-then-remount
        int restoresBeforePause2 = CompactNav.countOf("restore@");
        shell2.getApplication().dispatchPaused(shell2);
        check(rail2.getVisibility() == View.VISIBLE && margin(page2) == 13 + 196
                        && CompactNav.countOf("restore@") == restoresBeforePause2,
                "pause keeps rail, margin and CompactNav mounted");
        browser2.T.setVisibility(View.GONE);
        check(content2.firePreDraw() && rail2.getVisibility() == View.VISIBLE
                        && margin(page2) == 13 + 196
                        && CompactNav.countOf("restore@") == restoresBeforePause2,
                "pre-draw while paused passes through without visibility work");
        browser2.T.setVisibility(View.VISIBLE);
        shell2.getApplication().dispatchResumed(shell2);
        int syncsBeforeResume2 = CompactNav.countOf("sync(");
        check(content2.firePreDraw(), "resumed pre-draw needs no stale-frame suppression");
        check(rail2.getVisibility() == View.VISIBLE && margin(page2) == 13 + 196
                        && CompactNav.countOf("sync(") == syncsBeforeResume2,
                "resume keeps geometry and mounted CompactNav without re-sync");

        // ---- animation/drag: ticker must not overwrite in-flight width
        TabHost host2 = TabHost.forActivity(shell2);
        check(host2 != null, "forActivity exposes the installed host");
        int syncsBeforeAnim = CompactNav.countOf("sync(");
        host2.onRailWidthAnimationStart();
        rail2.setAnimatingWidth(120);
        Looper.runDue();
        check(rail2.widthPx() == 120 && margin(page2) == 13 + 196
                        && CompactNav.countOf("sync(") == syncsBeforeAnim,
                "ticker leaves margin and CompactNav untouched during width animation");
        int syncsBeforeAnimEnd = CompactNav.countOf("sync(");
        host2.onRailWidthAnimationEnd(60);
        check(margin(page2) == 13 + 60
                        && CompactNav.countOf("sync(") == syncsBeforeAnimEnd + 1,
                "final animation width applies margin and syncs CompactNav once");
        rail2.setFinalWidth(196);
        check(margin(page2) == 13 + 196, "Actions.resize still finalizes width after animation");

        // ---- settings as a separate Activity with no browser fragment
        Shell settings = new Shell();
        FrameLayout settingsContent = new FrameLayout();
        settings.contentView = settingsContent;
        FrameLayout settingsPage = new FrameLayout();
        FrameLayout.LayoutParams settingsLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        settingsLp.leftMargin = 7;
        settingsContent.addView(settingsPage, settingsLp);
        int syncsBeforeSettings = CompactNav.countOf("sync(");
        TabHost.install(settings);
        check(CompactNav.countOf("sync(") == syncsBeforeSettings,
                "installing separate Activity does not sync CompactNav");
        boolean browserFrameDraw = content2.firePreDraw();
        check(browserFrameDraw && CompactNav.countOf("sync(") == syncsBeforeSettings,
                "steady browser pre-draw does not sync CompactNav"
                        + " (syncs " + syncsBeforeSettings + "->" + CompactNav.countOf("sync(")
                        + ", rail=" + rail2.widthPx() + ", margin=" + margin(page2) + ")");
        boolean settingsFrameDraw = settingsContent.firePreDraw();
        check(browserFrameDraw && settingsFrameDraw,
                "separate Activity pre-draw draws normally without stale suppression");
        Rail settingsRail = (Rail) settingsContent.getChildAt(0);
        check(settingsRail.getVisibility() == View.GONE && margin(settingsPage) == 7
                        && CompactNav.countOf("sync(") == syncsBeforeSettings,
                "separate Activity has no rail, no margin shift and no CompactNav sync"
                        + " (syncs " + syncsBeforeSettings + "->" + CompactNav.countOf("sync(") + ")");
        check(ViewTreeObserver.activeCount() == 2, "each Activity owns one pre-draw listener");
        settings.getApplication().dispatchDestroyed(settings);
        check(settingsContent.getViewTreeObserver().listenerCount() == 0
                        && ViewTreeObserver.activeCount() == 1
                        && settingsContent.getChildCount() == 1,
                "destroying separate Activity releases its pre-draw listener and rail");

        // ---- reused page object refreshes titles on visibility transition
        mgr2.tabs.get(0).title = "复用标题";
        browser2.T.setVisibility(View.GONE);
        check(!content2.firePreDraw(), "hide before reuse suppresses one stale frame");
        check(content2.firePreDraw(), "steady hidden frame after reuse draws normally");
        browser2.T.setVisibility(View.VISIBLE);
        check(!content2.firePreDraw(), "show after reuse suppresses one stale frame");
        Looper.runDue();
        check("复用标题".equals(rail2.lastTitles.get(0)) && margin(page2) == 13 + 196,
                "visibility recovery schedules refresh to refresh reused page titles"
                        + " (titles=" + rail2.lastTitles + ", margin=" + margin(page2) + ")");

        shell2.getApplication().dispatchDestroyed(shell2);
        check(ViewTreeObserver.activeCount() == 0 && content2.getChildCount() == 1
                        && margin(page2) == 13,
                "destroying browser Activity releases listener, rail and margin");

        Shell noRoot = new Shell();
        TabHost.install(noRoot);
        check(noRoot.getApplication().callbackCount() == 0
                        && ViewTreeObserver.activeCount() == 0,
                "install with null contentRoot cleans up without listener or NPE");

        // ---- true Via form: rail belongs to q0, settings overlay never detaches/remounts
        CompactNav.reset();
        Shell shell3 = new Shell();
        FrameLayout content3 = new FrameLayout();
        shell3.contentView = content3;
        FrameLayout page3 = new FrameLayout();
        FrameLayout.LayoutParams page3Lp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        page3Lp.leftMargin = 5;
        content3.addView(page3, page3Lp);
        d browser3 = new d();
        d.Manager mgr3 = new d.Manager();
        mgr3.tabs.add(new d.Tab("标签A", "https://a.example"));
        mgr3.tabs.add(new d.Tab("标签B", "https://b.example"));
        d.Controller ctl3 = new d.Controller(mgr3);
        browser3.M0 = mgr3;
        browser3.o0 = ctl3;
        lr root3 = new lr(shell3);
        browser3.q0 = root3;
        browser3.T = root3;
        shell3.browser = browser3;
        int baseC = ((FrameLayout.LayoutParams) root3.c.getLayoutParams()).leftMargin;
        TabHost.install(shell3);
        check(content3.getChildCount() == 2 && content3.getChildAt(0) instanceof Rail,
                "install initially attaches rail to outer content root");
        Looper.runDue();
        check(content3.getChildCount() == 1 && content3.getChildAt(0) == page3,
                "q0 mode moves rail onto q0 and leaves outer content root untouched");
        Rail rail3 = (Rail) root3.getChildAt(2);
        check(root3.getChildCount() == 3 && root3.getChildAt(2) == rail3
                        && rail3.getParent() == root3 && rail3.getVisibility() == View.VISIBLE,
                "rail is q0 topmost child above background t and main content c");
        check(((FrameLayout.LayoutParams) root3.c.getLayoutParams()).leftMargin == baseC + 196,
                "only q0.c receives the left margin");
        check(((FrameLayout.LayoutParams) root3.t.getLayoutParams()).leftMargin == 0
                        && margin(page3) == 5,
                "background t and outer page stay full width");
        check(rail3.getOnApplyWindowInsetsListener() != null
                        && root3.c.getOnApplyWindowInsetsListener() != null
                        && rail3.requestApplyInsetsCount == 1,
                "q0.c keeps native insets, rail keeps its own listener and applies insets once");
        check(CompactNav.countOf("ctor@196") == 1 && CompactNav.countOf("sync(d@196)") == 1,
                "q0 mode mounts CompactNav with the rail (calls=" + CompactNav.calls + ")");
        check(content3.firePreDraw(), "post-mount pre-draw draws normally");

        // entering settings: o1() false, same q0 remains mounted underneath
        browser3.visibleFlag = false;
        int restoresBeforeSettings = CompactNav.countOf("restore@");
        int syncsBeforeSettings3 = CompactNav.countOf("sync(");
        int updatesBeforeSettings = rail3.updateCount;
        check(content3.firePreDraw(), "settings pre-draw passes through with q0 mounted");
        check(rail3.getParent() == root3 && root3.getChildAt(2) == rail3
                        && rail3.getVisibility() == View.VISIBLE
                        && ((FrameLayout.LayoutParams) root3.c.getLayoutParams()).leftMargin == baseC + 196
                        && CompactNav.countOf("restore@") == restoresBeforeSettings
                        && CompactNav.countOf("sync(") == syncsBeforeSettings3
                        && rail3.updateCount == updatesBeforeSettings,
                "entering settings has zero detach, hide, margin or CompactNav change");
        int callsBeforeSettings = ctl3.calls.size();
        rail3.actions.select(1);
        check(ctl3.calls.size() == callsBeforeSettings,
                "rail actions are ignored while o1() is false");

        // returning from settings: same q0 carries rail back, no remount frame
        mgr3.activeIndex = 1;
        browser3.visibleFlag = true;
        check(content3.firePreDraw(), "return pre-draw needs no stale suppression");
        check(rail3.getParent() == root3 && root3.getChildAt(2) == rail3
                        && rail3.getVisibility() == View.VISIBLE
                        && ((FrameLayout.LayoutParams) root3.c.getLayoutParams()).leftMargin == baseC + 196
                        && CompactNav.countOf("restore@") == restoresBeforeSettings
                        && CompactNav.countOf("sync(") == syncsBeforeSettings3,
                "returning from settings has zero detach or remount");
        Looper.runDue();
        check(rail3.lastActive == 1 && rail3.updateCount == updatesBeforeSettings + 1,
                "returning from settings refreshes deferred tab state"
                        + " (active=" + rail3.lastActive + ", updates=" + updatesBeforeSettings
                        + "->" + rail3.updateCount + ", pending=" + Looper.pendingCount() + ")");

        // q0 rebuilt: unwind old root and mount on new root
        lr root4 = new lr(shell3);
        browser3.q0 = root4;
        browser3.T = root4;
        int restoresBeforeRebind = CompactNav.countOf("restore@");
        check(!content3.firePreDraw(), "new q0 pre-draw suppresses one stale frame");
        check(root3.getChildCount() == 2
                        && ((FrameLayout.LayoutParams) root3.c.getLayoutParams()).leftMargin == baseC
                        && rail3.getParent() == root4 && root4.getChildAt(2) == rail3
                        && ((FrameLayout.LayoutParams) root4.c.getLayoutParams()).leftMargin == baseC + 196
                        && CompactNav.countOf("restore@") == restoresBeforeRebind + 1,
                "rebuilt q0 unwinds old root and reattaches rail with fresh margin");
        shell3.getApplication().dispatchDestroyed(shell3);
        check(root4.getChildCount() == 2
                        && ((FrameLayout.LayoutParams) root4.c.getLayoutParams()).leftMargin == baseC
                        && content3.getViewTreeObserver().listenerCount() == 0
                        && ViewTreeObserver.activeCount() == 0,
                "destroy unwinds q0 and releases the pre-draw listener");

        System.out.println("RESULT passed=" + passed + " failed=" + failed);
        System.exit(failed == 0 ? 0 : 1);
    }
}
"""


def main():
    keep = "--keep" in sys.argv[1:]
    if not TAB_HOST.is_file() or not TAB_SNAPSHOT.is_file():
        print("missing production sources: %s / %s" % (TAB_HOST, TAB_SNAPSHOT))
        return 2
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        print("javac/java not on PATH")
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="viapad_host_smoke_"))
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
        test = src / "HostSmoke.java"
        test.write_text(TEST_JAVA.lstrip("\n"), encoding="utf-8", newline="\n")
        sources.append(str(test))

        # Production files are compiled in place, never copied or modified.
        compile_cmd = [javac, "-encoding", "UTF-8", "-Xlint:none", "-d", str(out)]
        compile_cmd += sources + [str(TAB_SNAPSHOT), str(TAB_HOST)]
        cp = subprocess.run(compile_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        if cp.returncode != 0:
            print("JAVAC FAILED rc=%d" % cp.returncode)
            err = cp.stdout.decode("utf-8", errors="replace")
            try:
                print(err)
            except UnicodeEncodeError:
                print(err.encode("ascii", errors="backslashreplace").decode("ascii"))
            if keep:
                print("kept: %s" % tmp)
            return 1

        run = subprocess.run(
            [java, "-Dfile.encoding=UTF-8", "-cp", str(out), "HostSmoke"],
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
