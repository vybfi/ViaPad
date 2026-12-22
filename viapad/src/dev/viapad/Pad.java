package dev.viapad;

import android.app.Activity;

/** Minimal entry point. */
public final class Pad {
    public static void install(Activity a) {
        TabHost.install(a);
    }
}
