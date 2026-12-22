package dev.viapad;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewGroupOverlay;
import android.view.animation.DecelerateInterpolator;

/**
 * Visual-only rail width transitions.
 *
 * <p>Rail.widthPx() is the committed layout width. Frames change a non-interactive overlay
 * on the rail's real parent, so the WebView is laid out only at the start/end key points.
 * The overlay is drawn on contentRoot (not clipped to the rail) and is never hit-tested,
 * so a shrinking or growing rail never leaves a gap or steals clicks from the page.</p>
 */
final class RailMotion {

    private static final int DURATION_MS = 200;

    private final Activity activity;
    private final Rail rail;
    private final ViewGroup host;
    private final float density;

    private ValueAnimator animator;
    private Ghost ghost;
    private int visual;
    private int targetWidth;
    private boolean active;
    private boolean dragging;
    private boolean fadeOut;

    private int handleColor;
    private int hairlineColor;

    RailMotion(Activity a, Rail rail) {
        this.activity = a;
        this.rail = rail;
        View root = a.findViewById(android.R.id.content);
        this.host = root instanceof ViewGroup ? (ViewGroup) root : null;
        this.density = a.getResources().getDisplayMetrics().density;
    }

    void colors(int handle, int hairline) {
        handleColor = handle;
        hairlineColor = hairline;
        if (ghost != null) {
            ghost.colors(handle, hairline);
            ghost.invalidate();
        }
    }

    boolean isActive() {
        return active || dragging;
    }

    int visualWidth() {
        return active || dragging ? visual : rail.widthPx();
    }

    /** Smooth 200ms transition; a tap during an active run reverses from the live visual width. */
    void runTo(int target) {
        int from = visualWidth();
        int base = rail.widthPx();
        int need = Math.max(Math.max(from, target), base);
        stopAnimator();
        active = true;
        dragging = false;
        targetWidth = target;
        fadeOut = target < base;
        visual = from;
        ensureGhost(need);
        ghostAlpha(1f);
        // Collapsing commits first, so the page slides under the shrinking visual layer
        // instead of exposing the parent background. Expanding commits at the end.
        if (target < base) {
            rail.commitWidth(target);
        }
        paint();
        animator = ValueAnimator.ofInt(from, target);
        animator.setDuration(DURATION_MS);
        animator.setInterpolator(new DecelerateInterpolator(1.15f));
        animator.addUpdateListener(new ValueAnimator.AnimatorUpdateListener() {
            @Override
            public void onAnimationUpdate(ValueAnimator a) {
                if (a != animator) {
                    return;
                }
                visual = ((Integer) a.getAnimatedValue()).intValue();
                paint();
                fade(a.getAnimatedFraction());
            }
        });
        animator.addListener(new AnimatorListenerAdapter() {
            @Override
            public void onAnimationEnd(Animator a) {
                if (a != animator) {
                    return;
                }
                int end = targetWidth;
                animator = null;
                active = false;
                rail.commitWidth(end);
                paint();
                ghostAlpha(1f);
                clearGhost();
            }
        });
        animator.start();
    }

    /** Begins a drag without committing every frame; captureW covers the full drag range. */
    void beginDrag(int captureW) {
        stopAnimator();
        active = false;
        dragging = true;
        fadeOut = false;
        visual = rail.widthPx();
        ensureGhost(captureW);
        ghostAlpha(1f);
        paint();
    }

    void setVisual(int px) {
        visual = px;
        paint();
    }

    /** Commits the final drag width before removing the visual layer. */
    void end() {
        dragging = false;
        visual = rail.widthPx();
        clearGhost();
    }

    /** Commits the pending animation target (used when the system hides the rail). */
    void finish() {
        if (dragging) {
            end();
            return;
        }
        if (!active) {
            return;
        }
        int target = targetWidth;
        stopAnimator();
        active = false;
        rail.commitWidth(target);
        paint();
        clearGhost();
    }

    /** Drops the visual layer without changing committed width (detach / cancel). */
    void abort() {
        stopAnimator();
        active = false;
        dragging = false;
        clearGhost();
    }

    private void stopAnimator() {
        ValueAnimator old = animator;
        animator = null;
        if (old != null) {
            old.cancel();
        }
    }

    private void ensureGhost(int needW) {
        if (host == null || needW <= 0) {
            return;
        }
        if (ghost != null && ghost.bitmap() != null && ghost.bitmap().getWidth() >= needW) {
            return;
        }
        clearGhost();
        int h = rail.getHeight();
        if (h <= 0) {
            return;
        }
        Bitmap bm = rail.snapshot(needW);
        if (bm == null) {
            return;
        }
        ghost = new Ghost(activity, bm, handleColor, hairlineColor, density);
        ghost.measure(View.MeasureSpec.makeMeasureSpec(bm.getWidth(), View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY));
        ghost.layout(rail.getLeft(), rail.getTop(), rail.getLeft() + bm.getWidth(), rail.getTop() + h);
        host.getOverlay().add(ghost);
    }

    private void paint() {
        if (ghost != null) {
            ghost.clip(visual);
            ghost.invalidate();
        }
    }

    private void fade(float fraction) {
        if (fadeOut) {
            ghostAlpha(fraction <= 0.6f ? 1f : Math.max(0f, 1f - (fraction - 0.6f) / 0.4f));
        } else {
            ghostAlpha(Math.min(1f, 0.85f + fraction * 0.6f));
        }
    }

    private void ghostAlpha(float alpha) {
        if (ghost != null) {
            ghost.setAlpha(alpha);
        }
    }

    private void clearGhost() {
        if (ghost != null) {
            if (host != null) {
                host.getOverlay().remove(ghost);
            }
            ghost.release();
            ghost = null;
        }
    }

    /** Non-interactive visual layer: touches go to whatever is underneath it. */
    private static final class Ghost extends View {
        private Bitmap bitmap;
        private int clip;
        private final Paint handlePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint hairPaint = new Paint();
        private final float density;

        Ghost(Activity a, Bitmap bm, int handle, int hairline, float density) {
            super(a);
            this.bitmap = bm;
            this.clip = bm.getWidth();
            this.density = density;
            setClickable(false);
            setFocusable(false);
            handlePaint.setStyle(Paint.Style.STROKE);
            handlePaint.setStrokeCap(Paint.Cap.ROUND);
            handlePaint.setStrokeWidth(2f * density);
            colors(handle, hairline);
        }

        void colors(int handle, int hairline) {
            handlePaint.setColor(handle);
            hairPaint.setColor(hairline);
        }

        void clip(int px) {
            clip = px;
        }

        Bitmap bitmap() {
            return bitmap;
        }

        void release() {
            bitmap = null;
        }

        @Override
        protected void onDraw(Canvas c) {
            Bitmap b = bitmap;
            if (b == null) {
                return;
            }
            int right = Math.max(0, Math.min(b.getWidth(), clip));
            c.save();
            c.clipRect(0, 0, right, b.getHeight());
            c.drawBitmap(b, 0, 0, null);
            c.restore();
            if (right > 0) {
                float w = Math.max(1f, density * 0.75f);
                c.drawRect(right - w, 0, right, b.getHeight(), hairPaint);
                float x = right - handlePaint.getStrokeWidth() * 1.5f;
                float mid = b.getHeight() / 2f;
                float half = 22f * density;
                c.drawLine(x, mid - half, x, mid + half, handlePaint);
            }
        }

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            return false;
        }
    }
}
