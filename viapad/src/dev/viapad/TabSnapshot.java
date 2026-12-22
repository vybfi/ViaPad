package dev.viapad;

import java.util.ArrayList;
import java.util.List;

/** Pure-Java tab snapshot comparison used by {@link TabHost}. */
public final class TabSnapshot {
    public final List<Object> tabs;
    public final List<String> titles;
    public final int active;

    private TabSnapshot(List<?> tabs, List<String> titles, int active) {
        List<?> sourceTabs = tabs == null ? new ArrayList<Object>() : tabs;
        List<String> sourceTitles = titles == null ? new ArrayList<String>() : titles;
        this.tabs = new ArrayList<Object>(sourceTabs);
        this.titles = new ArrayList<String>(sourceTitles);
        this.active = normalizeActive(active, this.tabs.size());
    }

    public static TabSnapshot capture(List<?> tabs, int active, List<String> titles) {
        return new TabSnapshot(tabs, titles, active);
    }

    /** Identity-based comparison: tab objects are compared with ==, never equals(). */
    public static boolean sameIdentities(List<?> a, List<?> b) {
        if (a == b) {
            return true;
        }
        if (a == null || b == null || a.size() != b.size()) {
            return false;
        }
        for (int i = 0; i < a.size(); i++) {
            if (a.get(i) != b.get(i)) {
                return false;
            }
        }
        return true;
    }

    public static boolean changed(TabSnapshot previous, TabSnapshot next) {
        if (previous == null || next == null) {
            return previous != next;
        }
        return previous.active != next.active
                || !sameValues(previous.titles, next.titles)
                || !sameIdentities(previous.tabs, next.tabs);
    }

    /** Full equality check used for redraw decisions. */
    public boolean matches(List<?> currentTabs, int currentActive, List<String> currentTitles) {
        return sameIdentities(this.tabs, currentTabs)
                && this.active == normalizeActive(currentActive, this.tabs.size())
                && sameValues(this.titles, currentTitles);
    }

    /** Action gate: only the same tab objects in the same order, regardless of titles/active. */
    public boolean sameTabBatch(List<?> currentTabs) {
        return sameIdentities(this.tabs, currentTabs);
    }

    public Object tabAt(int index) {
        return index >= 0 && index < tabs.size() ? tabs.get(index) : null;
    }

    private static boolean sameValues(List<String> a, List<String> b) {
        if (a == b) {
            return true;
        }
        if (a == null || b == null || a.size() != b.size()) {
            return false;
        }
        for (int i = 0; i < a.size(); i++) {
            String left = a.get(i);
            String right = b.get(i);
            if (left == null ? right != null : !left.equals(right)) {
                return false;
            }
        }
        return true;
    }

    private static int normalizeActive(int active, int size) {
        return active >= 0 && active < size ? active : -1;
    }
}
