package dev.viapad;

/**
 * Shared low-contrast palette for ViaPad's native tablet chrome.
 *
 * <p>A bright, slightly cool grey-white plane instead of a black panel, so grey browser
 * chrome sits next to a white page without a hard black frame. Text stays dark enough for
 * legibility while secondary labels recede. Constants only; no Android types are referenced
 * so the class compiles in plain-JVM smoke harnesses as well as against android.jar.</p>
 *
 * <p>Light constants are the default. Dark constants are the same family, lifted off pure
 * black, for night mode or a genuinely dark toolbar surface.</p>
 */
final class SoftTheme {

    private SoftTheme() {
    }

    // ------------------------------------------------------------------ light

    /** Rail / toolbar / status plane: cool paper grey, not pure white, not black. */
    static final int SURFACE = 0xFFEFF1F4;
    /** Slightly deeper plane for pressed or recessed groups (toolbar row, icon strip). */
    static final int SURFACE_ALT = 0xFFE8EBEF;
    /** Primary label: soft slate, lower contrast than black but still >= 7:1 on SURFACE. */
    static final int TEXT = 0xFF394451;
    /** Secondary label (tab count, header, close marks): lighter slate. */
    static final int TEXT_MUTED = 0xFF6B7686;
    /** Faintest decorative stroke: hairlines and separators. */
    static final int HAIRLINE = 0xFFD9DEE5;
    /** Row background at rest: flat, no card. */
    static final int ITEM_BG = 0x00000000;
    /** Selected tab pill: pale grey-blue, deliberately quiet. */
    static final int SELECTED_BG = 0xFFDCE4EE;
    /** Text on the selected pill: same slate as primary, weight carries selection. */
    static final int SELECTED_TEXT = 0xFF2F3B4A;
    /** Quiet accent for the active marker / emphasis where a hue is needed. */
    static final int ACCENT = 0xFF5B7FA6;
    /** Address / search entry: weak grey-blue wash with a soft rounded shape. */
    static final int ENTRY_BG = 0xFFE1E6EC;
    /** New-tab strip: even weaker than the entry, almost flat. */
    static final int NEW_BG = 0xFFE5E9EE;
    /** Pressed state fill for entry / rows. */
    static final int PRESSED_BG = 0xFFD3DAE3;
    /** Ripple / touch feedback colour on light surfaces. */
    static final int RIPPLE = 0x33394451;
    /** Navigation icon tint: slate, never pure white, never pure black. */
    static final int ICON_TINT = 0xFF45505E;
    /** Disabled / inactive icon tint. */
    static final int ICON_MUTED = 0xFF98A2AE;
    /** Brighter highlight layer on selected entry. */
    static final int SELECTED_BG_STRONG = 0xFFD3DDE9;

    // ------------------------------------------------------------------ dark

    /** Night surface: lifted charcoal, avoids pure-black glare contrast with white pages. */
    static final int DARK_SURFACE = 0xFF20242A;
    static final int DARK_SURFACE_ALT = 0xFF262B32;
    static final int DARK_TEXT = 0xFFE4E8EE;
    static final int DARK_TEXT_MUTED = 0xFF9AA5B3;
    static final int DARK_HAIRLINE = 0xFF333A44;
    static final int DARK_ITEM_BG = 0x00000000;
    static final int DARK_SELECTED_BG = 0xFF333C48;
    static final int DARK_SELECTED_TEXT = 0xFFF0F3F7;
    static final int DARK_ACCENT = 0xFF8FB0D6;
    static final int DARK_ENTRY_BG = 0xFF2D343D;
    static final int DARK_NEW_BG = 0xFF2A3038;
    static final int DARK_PRESSED_BG = 0xFF3A434F;
    static final int DARK_RIPPLE = 0x33E4E8EE;
    static final int DARK_ICON_TINT = 0xFFD2D9E2;
    static final int DARK_ICON_MUTED = 0xFF6E7A89;
    static final int DARK_SELECTED_BG_STRONG = 0xFF3D4856;

    // ------------------------------------------------------------------ shared

    /** Corner radius for the address / search entry pill, in dp. */
    static final int ENTRY_RADIUS_DP = 9;
    /** Horizontal inset of the entry pill inside the rail column, in dp. */
    static final int ENTRY_INSET_DP = 8;
}
