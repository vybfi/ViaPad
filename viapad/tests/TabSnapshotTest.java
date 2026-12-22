package dev.viapad;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Offline regression test: javac -d <tmp> ViaPad/src/dev/viapad/TabSnapshot.java ViaPad/tests/TabSnapshotTest.java */
public final class TabSnapshotTest {
    /** equals() intentionally compares title only; TabHost must use object identity. */
    private static final class Tab {
        final String title;

        Tab(String title) {
            this.title = title;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Tab && title.equals(((Tab) other).title);
        }

        @Override
        public int hashCode() {
            return title.hashCode();
        }
    }

    public static void main(String[] args) {
        Tab a = new Tab("A");
        Tab b = new Tab("B");
        Tab aReplacement = new Tab("A");

        TabSnapshot first = TabSnapshot.capture(Arrays.asList(a, b), 0, Arrays.asList("A", "B"));
        TabSnapshot sameCopy = TabSnapshot.capture(
                new ArrayList<Object>(Arrays.asList(a, b)), 0, Arrays.asList("A", "B"));
        check(!TabSnapshot.changed(first, sameCopy), "equal snapshot must not redraw");

        TabSnapshot activeChanged = TabSnapshot.capture(
                Arrays.asList(a, b), 1, Arrays.asList("A", "B"));
        check(TabSnapshot.changed(first, activeChanged), "active change must redraw");

        TabSnapshot identityChanged = TabSnapshot.capture(
                Arrays.asList(aReplacement, b), 0, Arrays.asList("A", "B"));
        check(TabSnapshot.changed(first, identityChanged),
                "replaced tab object with same title must redraw");
        check(!TabSnapshot.sameIdentities(first.tabs, identityChanged.tabs),
                "equals()-equal but distinct objects must not match identity");

        TabSnapshot titleChanged = TabSnapshot.capture(
                Arrays.asList(a, b), 0, Arrays.asList("A2", "B"));
        check(TabSnapshot.changed(first, titleChanged), "title change must redraw");

        check(first.sameTabBatch(Arrays.asList(a, b)),
                "unchanged live list must pass action reconfirmation");
        check(!first.sameTabBatch(Arrays.asList(aReplacement, b)),
                "swapped tab object must block stale close/select");
        check(first.sameTabBatch(Arrays.asList(a, b)),
                "active change must not block close/select");
        check(first.sameTabBatch(Arrays.asList(a, b)),
                "title change must not block close/select");
        check(!first.sameTabBatch(Arrays.asList(a, b, new Tab("C"))),
                "count change must block stale action");
        check(TabSnapshot.changed(first, titleChanged),
                "title change must still redraw");
        check(TabSnapshot.changed(first, activeChanged),
                "active change must still redraw");
        check(first.tabAt(0) == a && first.tabAt(9) == null, "tabAt bounds");
        check(TabSnapshot.sameIdentities(null, null), "null identity lists match");
        check(!TabSnapshot.sameIdentities(null, first.tabs), "null vs non-null mismatch");

        System.out.println("TAB_SNAPSHOT_TEST_OK");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
