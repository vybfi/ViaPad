package dev.viapad.bootstrap;

import android.app.Activity;
import android.app.AppComponentFactory;
import android.app.Application;
import android.content.BroadcastReceiver;
import android.content.ContentProvider;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.util.Log;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Collections;
import java.util.Map;
import java.util.WeakHashMap;

/**
 * ViaPad integration point.
 *
 * The browser's own code stays untouched: this factory is only referenced from
 * the manifest's android:appComponentFactory attribute. It delegates every
 * instantiation to the platform (the same behaviour androidx's
 * CoreComponentFactory had) and adds one lifecycle callback so a pad UI module
 * can attach itself to the browser's main shell activity.
 */
public class PadAppFactory extends AppComponentFactory {

    public static final String TAG = "ViaPad";

    /** The only activity we ever touch. Any other activity (protocol pages,
     *  custom tabs, trampolines, pickers) is left completely alone. */
    public static final String TARGET_ACTIVITY = "mark.via.Shell";

    /** Optional pad UI module written under ViaPad/src. Exported entry point:
     *  public static void install(android.app.Activity activity) */
    public static final String PAD_CLASS = "dev.viapad.Pad";

    private static final Map<Application, Boolean> HOOKED =
            Collections.synchronizedMap(new WeakHashMap<Application, Boolean>());
    private static final Map<Activity, Boolean> ATTACHED =
            Collections.synchronizedMap(new WeakHashMap<Activity, Boolean>());

    private static volatile boolean padMissingLogged = false;

    // ---------------------------------------------------------------- factory

    @Override
    public Application instantiateApplication(ClassLoader cl, String className)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        Application app = super.instantiateApplication(cl, className);
        Object unwrapped = unwrap(app);
        if (unwrapped instanceof Application) {
            app = (Application) unwrapped;
        }
        hook(app, cl);
        return app;
    }

    @Override
    public Activity instantiateActivity(ClassLoader cl, String className, Intent intent)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        Activity a = super.instantiateActivity(cl, className, intent);
        Object unwrapped = unwrap(a);
        return unwrapped instanceof Activity ? (Activity) unwrapped : a;
    }

    @Override
    public ContentProvider instantiateProvider(ClassLoader cl, String className)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        return (ContentProvider) unwrap(super.instantiateProvider(cl, className));
    }

    @Override
    public BroadcastReceiver instantiateReceiver(ClassLoader cl, String className, Intent intent)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        return (BroadcastReceiver) unwrap(super.instantiateReceiver(cl, className, intent));
    }

    @Override
    public android.app.Service instantiateService(ClassLoader cl, String className, Intent intent)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        return (android.app.Service) unwrap(super.instantiateService(cl, className, intent));
    }

    /** Mirrors androidx.core.app.CoreComponentFactory's ComponentFactory hook so
     *  nothing that the original build relied on changes behaviour. */
    private static Object unwrap(Object obj) {
        if (obj == null) {
            return null;
        }
        try {
            Class<?> cf = Class.forName("androidx.core.app.ComponentFactory", true,
                    obj.getClass().getClassLoader());
            if (cf.isInstance(obj)) {
                Method m = cf.getMethod("getComponent");
                Object inner = m.invoke(obj);
                if (inner != null) {
                    return inner;
                }
            }
        } catch (Throwable ignored) {
            // androidx not on this class loader, or no ComponentFactory support.
        }
        return obj;
    }

    // ------------------------------------------------------------- lifecycle

    private static void hook(final Application app, final ClassLoader cl) {
        if (app == null) {
            return;
        }
        synchronized (HOOKED) {
            if (HOOKED.containsKey(app)) {
                return;
            }
            HOOKED.put(app, Boolean.TRUE);
        }
        try {
            app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
                @Override
                public void onActivityCreated(Activity activity, android.os.Bundle state) {
                    attach(activity, cl);
                }

                @Override
                public void onActivityStarted(Activity activity) {
                }

                @Override
                public void onActivityResumed(Activity activity) {
                }

                @Override
                public void onActivityPaused(Activity activity) {
                }

                @Override
                public void onActivityStopped(Activity activity) {
                }

                @Override
                public void onActivitySaveInstanceState(Activity activity, android.os.Bundle outState) {
                }

                @Override
                public void onActivityDestroyed(Activity activity) {
                    ATTACHED.remove(activity);
                }
            });
            Log.i(TAG, "lifecycle callbacks registered on " + app.getClass().getName());
        } catch (Throwable t) {
            Log.w(TAG, "registerActivityLifecycleCallbacks failed", t);
        }
    }

    private static void attach(final Activity activity, final ClassLoader cl) {
        if (activity == null || !TARGET_ACTIVITY.equals(activity.getClass().getName())) {
            return;
        }
        synchronized (ATTACHED) {
            if (ATTACHED.containsKey(activity)) {
                return;
            }
            ATTACHED.put(activity, Boolean.TRUE);
        }
        final Runnable installer = new Runnable() {
            @Override
            public void run() {
                installPad(activity, cl);
            }
        };
        try {
            activity.getWindow().getDecorView().post(installer);
        } catch (Throwable t) {
            installer.run();
        }
    }

    private static void installPad(Activity activity, ClassLoader cl) {
        ClassLoader loader = cl != null ? cl : activity.getClass().getClassLoader();
        try {
            Class<?> pad = Class.forName(PAD_CLASS, true, loader);
            Method m = pad.getMethod("install", Activity.class);
            m.invoke(null, activity);
            Log.i(TAG, "Pad.install invoked on " + TARGET_ACTIVITY);
        } catch (ClassNotFoundException e) {
            if (!padMissingLogged) {
                padMissingLogged = true;
                Log.i(TAG, "pad module absent (" + PAD_CLASS + "); running stock browser UI");
            }
        } catch (InvocationTargetException e) {
            Log.w(TAG, "Pad.install threw", e.getCause() != null ? e.getCause() : e);
        } catch (Throwable t) {
            Log.w(TAG, "Pad.install unavailable", t);
        }
    }
}
