"""The theme of Studio: typography, palette and the style of every standard control."""

import re
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontInfo, QPalette
from PySide6.QtWidgets import QApplication

from autopilot_next.ui.toolkit import tokens as theme
from autopilot_next.ui.toolkit.icons import _PATHS, ASSETS, app_icon, bright, icon, mark, tile  # noqa: F401  Used by the pages.
from autopilot_next.ui.toolkit.tokens import DARK, LIGHT, tokens  # noqa: F401

RADIUS = 9
CONTROL = 33
# What Windows and the desktop call normal text is 12 pixels high. More than that is a wish for larger text.
USUAL = 12
_larger = 1.0


def larger():
    """How much larger than usual this desktop asks text to be."""
    return _larger


def sized(font, pixels, weight=None):
    """The font in a size that may be a fraction of a pixel."""
    result = QFont(font)
    result.setPointSizeF(pixels * _larger * 72 / 96)
    if weight:
        result.setWeight(weight)
    return result


def _application() -> QApplication:
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise TypeError('The application has not started.')  # A mistake in Studio, never one of the user.
    return app


def _system_changed(scheme):
    if _application().property('studioMode') == 'System':
        apply_theme('System')


def apply_theme(mode='System'):
    """Apply the stored user preference and follow desktop changes while in System."""
    global _larger  # noqa: PLW0603  One application has one theme.
    app = _application()
    from autopilot_next.ui.toolkit.text_selection import install

    install()
    if mode not in ('Dark', 'Light'):
        mode = 'System'
    if not app.property('studioMode'):
        app.setStyle('Fusion')
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
        _larger = min(1.6, max(1.0, QFontInfo(font).pixelSize() / USUAL)) if sys.platform == 'win32' else 1.0
        if sys.platform == 'win32':
            font.setFamily('Segoe UI')
        font.setPixelSize(round(13 * _larger))
        # The shapes and widths of the design, instead of ones moved to whole pixels.
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        app.setFont(font)
        app.styleHints().colorSchemeChanged.connect(_system_changed)
    app.setProperty('studioMode', mode)
    # Title bars, menus and file dialogs of the system follow the same choice.
    app.styleHints().setColorScheme({'Dark': Qt.ColorScheme.Dark, 'Light': Qt.ColorScheme.Light}.get(mode, Qt.ColorScheme.Unknown))
    dark = mode == 'Dark' or (mode == 'System' and app.styleHints().colorScheme() == Qt.ColorScheme.Dark)
    theme.use(DARK if dark else LIGHT)
    colours = theme.tokens()
    palette = QPalette()
    roles = dict(
        Window='bg',
        WindowText='ink',
        Text='ink',
        ButtonText='ink',
        Button='panel',
        Base='panel',
        AlternateBase='bg',
        Highlight='accent',
        HighlightedText='white',
        ToolTipBase='elevated',
        ToolTipText='ink',
        PlaceholderText='muted',
        Link='info',
        LinkVisited='info',
        Accent='accent',
        Light='elevated',
        Mid='border',
        Dark='scroll',
    )
    for role, key in roles.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(colours.get(key, key)))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colours['disabled']))
    app.setPalette(palette)
    present = set(QFontDatabase.families())
    mono = next(
        (name for name in ('Cascadia Mono', 'Consolas') if name in present),
        QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family(),
    )
    style = _STYLE % dict(colours, mono=mono, radius=RADIUS, height=CONTROL - 2, assets=ASSETS.as_posix())
    app.setStyleSheet(style if _larger == 1 else re.sub(r'font-size: (\d+)px', lambda m: f'font-size: {round(int(m[1]) * _larger)}px', style))


# Qt counts the padding of a QToolTip twice, so it is half of what shows.
_STYLE = """
QMainWindow { background: %(bg)s; }
QDialog, QMessageBox { background: %(sheet)s; }
#topbar { background: %(bar)s; border: none; border-bottom: 1px solid %(hair)s; }
#dialogHeader { background: %(bar)s; border: none; border-bottom: 1px solid %(hair)s; }
#dialogName { color: %(muted)s; }
#rail { background: %(side)s; border: none; border-right: 1px solid %(hair)s; }
#panel, QGroupBox, QTabWidget::pane, #card {
    background: %(glass)s; border: 1px solid %(glass_edge)s; border-top-color: %(rim)s; border-radius: 14px;
}
QTabWidget::pane { border-radius: 10px; }
QGroupBox { margin-top: 9px; padding: 12px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
#card { border-radius: 16px; }
#popup { background: %(elevated)s; border: 1px solid %(border)s; border-radius: 12px; }
#toast { background: %(elevated)s; color: %(ink)s; border: 1px solid %(edge)s; border-radius: 17px; padding: 7px 16px; }
#heading { font-size: 25px; font-weight: 600; }
#brand { font-size: 17px; font-weight: 600; }
#section { font-size: 15px; font-weight: 600; }
#muted { color: %(muted)s; }
#small { color: %(muted)s; font-size: 12px; }
#success { color: %(success)s; }
#warning { color: %(warning)s; }
#danger { color: %(danger)s; }
#hero { font-size: 25px; font-weight: 600; }
#bubble { background: %(selection)s; color: %(ink)s; border-radius: 14px; padding: 9px 14px; font-size: 14px; }
QTextBrowser#prose { background: transparent; border: none; padding: 0; font-size: 14px; }
#composer { background: %(write)s; border: 1px solid %(write_edge)s; border-radius: 20px; }
#composer[active="true"] { border-color: %(focus)s; }
QPlainTextEdit#entry { background: transparent; border: none; padding: 0; font-size: 15px; }
#code { font-family: "%(mono)s"; font-size: 13px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QPushButton, QToolButton, QComboBox {
    background: %(glass)s; color: %(ink)s; border: 1px solid %(glass_edge)s; border-top-color: %(rim)s;
    border-radius: %(radius)dpx; selection-background-color: %(accent)s; selection-color: white;
}
QLineEdit, QTextEdit, QPlainTextEdit, QListView, QTreeView, QTableView, QAbstractSpinBox {
    background: %(field)s; color: %(ink)s; border: 1px solid %(border)s;
    border-radius: %(radius)dpx; selection-background-color: %(accent)s; selection-color: white;
}
QLineEdit, QTextEdit, QPlainTextEdit { placeholder-text-color: %(muted)s; }
QPushButton, QToolButton, QLineEdit, QComboBox, QAbstractSpinBox { min-height: %(height)dpx; }
QPushButton { padding: 0 13px; }
QToolButton { padding: 0 5px; }
QPushButton#tool { padding: 0; }
QLineEdit > QToolButton { min-height: 0; padding: 0; border: 0; background: transparent; }
QLineEdit, QAbstractSpinBox { padding: 0 8px; border-color: %(edge)s; }
QAbstractSpinBox { padding-right: 0; }
QAbstractSpinBox QLineEdit, QComboBox QLineEdit { background: transparent; border: none; padding: 0; min-height: 0; }
QLineEdit { lineedit-clear-button-icon: url("%(assets)s/clear-%(picture)s.svg"); }
QLineEdit:read-only { color: %(secondary)s; }
QPlainTextEdit, QTextEdit { padding: 6px; }
QComboBox { padding: 0 6px 0 11px; }
QComboBox:editable { background: %(field)s; border-color: %(edge)s; }
QComboBox::drop-down { subcontrol-origin: border; subcontrol-position: center right; width: 28px; border: none; }
QComboBox::down-arrow { image: url("%(assets)s/down-%(picture)s.svg"); width: 12px; height: 12px; }
QComboBox::down-arrow:disabled { image: none; }
QComboBox QAbstractItemView { background: %(elevated)s; border: 1px solid %(border)s; border-radius: 0; padding: 4px; outline: 0; }
QComboBox QAbstractItemView::item { padding: 6px 8px; border-radius: 6px; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { subcontrol-origin: border; width: 22px; border: none; background: transparent; }
QAbstractSpinBox::up-button { subcontrol-position: top right; }
QAbstractSpinBox::down-button { subcontrol-position: bottom right; }
QAbstractSpinBox::up-arrow { image: url("%(assets)s/up-%(picture)s.svg"); width: 10px; height: 10px; }
QAbstractSpinBox::down-arrow { image: url("%(assets)s/down-%(picture)s.svg"); width: 10px; height: 10px; }
QDateTimeEdit::drop-down { subcontrol-origin: border; subcontrol-position: center right; width: 26px; border: none; }
QDateTimeEdit::down-arrow { image: url("%(assets)s/down-%(picture)s.svg"); width: 12px; height: 12px; }
QPushButton#subtle, QToolButton, QPushButton#tool { background: transparent; border-color: transparent; }
QPushButton:hover, QPushButton#subtle:hover, QToolButton:hover, QPushButton#tool:hover, QComboBox:hover {
    background: %(glass_hover)s; border-color: %(glass_edge)s;
}
QPushButton:pressed, QPushButton#subtle:pressed, QToolButton:pressed, QPushButton#tool:pressed { background: %(pressed)s; }
QPushButton#primary, QPushButton#round, QPushButton:checked, QPushButton#subtle:checked, QToolButton:checked {
    background: %(on)s; color: white; border-color: %(on_edge)s;
}
QPushButton#primary:hover, QPushButton#round:hover, QPushButton:checked:hover, QPushButton#subtle:checked:hover { background: %(on_hover)s; }
QPushButton#primary:pressed, QPushButton#round:pressed { background: %(on_press)s; }
QPushButton#primary:focus, QPushButton#round:focus, QPushButton:checked:focus { border-color: %(ink)s; }
QPushButton#danger { color: %(danger)s; }
QPushButton#danger:hover { border-color: %(danger)s; }
QPushButton#round, QPushButton#circle { border-radius: 17px; padding: 0; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px; }
QPushButton#chip { border-radius: 16px; }
QComboBox#pill { border-radius: 16px; padding-left: 12px; }
QPushButton#link { background: transparent; border-color: transparent; color: %(info)s; padding: 0 6px; }
QPushButton#link:hover { background: %(glass_hover)s; }
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#round:disabled, QLineEdit:disabled, QComboBox:disabled,
QToolButton:disabled, QAbstractSpinBox:disabled {
    background: %(row)s; color: %(disabled)s; border-color: %(line)s;
}
QPushButton#round:disabled { background: %(selection)s; border-color: %(border)s; }
QPushButton#subtle:disabled, QPushButton#tool:disabled, QPushButton#link:disabled { background: transparent; border-color: transparent; }
QAbstractItemView::indicator, QCheckBox::indicator { width: 16px; height: 16px; border-radius: 5px; border: 1px solid %(edge)s; background: %(field)s; }
QRadioButton::indicator { width: 16px; height: 16px; border-radius: 9px; border: 1px solid %(edge)s; background: %(field)s; }
QAbstractItemView::indicator:hover, QCheckBox::indicator:hover, QRadioButton::indicator:hover { border-color: %(focus)s; }
QAbstractItemView::indicator:checked, QCheckBox::indicator:checked { background: %(accent)s; border-color: %(focus)s; image: url("%(assets)s/check.svg"); }
QRadioButton::indicator:checked { background: %(accent)s; border-color: %(focus)s; image: url("%(assets)s/dot.svg"); }
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled { border-color: %(border)s; background: %(row)s; }
QCheckBox, QRadioButton { spacing: 8px; padding: 2px; border: 1px solid transparent; border-radius: 6px; }
QListView, QTreeView, QTableView, QPushButton, QToolButton, QCheckBox, QRadioButton, QComboBox, QTabBar { outline: 0; }
QTreeView { alternate-background-color: %(hover)s; }
QTableView { gridline-color: %(line)s; alternate-background-color: %(hover)s; border-radius: 14px; }
QTableView#plans { selection-background-color: transparent; }
QTableView#plans::item, QTableView#plans::item:selected, QTableView#plans::item:hover { background: transparent; }
QTableView, QListView#runs { background: %(glass)s; border-color: %(glass_edge)s; border-top-color: %(rim)s; }
QHeaderView { background: transparent; border: none; }
QHeaderView::section, QTableCornerButton::section {
    background: transparent; color: %(muted)s; padding: 6px 8px; font-size: 12px;
    border: none; border-bottom: 1px solid %(line)s; font-weight: 400; text-align: left;
}
QHeaderView#plans::section { padding: 0 6px 0 0; }
QHeaderView#plans::section:first { padding-left: 23px; }
QHeaderView::up-arrow { image: url("%(assets)s/up-%(picture)s.svg"); width: 9px; height: 9px; subcontrol-origin: padding; subcontrol-position: center right; }
QHeaderView::down-arrow { image: url("%(assets)s/down-%(picture)s.svg"); width: 9px; height: 9px; subcontrol-origin: padding; subcontrol-position: center right; }
QHeaderView#plans::up-arrow, QHeaderView#plans::down-arrow { image: none; width: 0; height: 0; }
QListView::item { padding: 6px 8px; border-radius: 8px; }
QTreeView::item { padding: 4px 2px; }
QTableView::item { padding: 2px 6px; border: none; }
QListView::item:hover, QTreeView::item:hover, QTableView::item:hover { background: %(hover)s; }
QListView::item:selected, QTreeView::item:selected, QTableView::item:selected {
    background: %(selection)s; color: %(ink)s;
}
QListView#history { background: transparent; border: 1px solid transparent; }
QListView#selector { background: %(glass)s; border: 1px solid %(glass_edge)s; border-top-color: %(rim)s; border-radius: 19px; }
QLineEdit#quiet { background: transparent; border-color: transparent; padding: 0 9px; font-size: 14px; border-radius: 8px; }
QLineEdit#quiet:hover { background: %(row)s; }
QLineEdit#quiet:focus { background: %(field)s; border-color: %(focus)s; }
QMenu { background: %(elevated)s; color: %(ink)s; padding: 6px; border: 1px solid %(border)s; border-radius: 12px; }
QMenu::item { padding: 7px 26px 7px 10px; border-radius: 7px; }
QMenu::icon { padding-left: 9px; }
QMenu::item:selected { background: %(selection)s; color: %(ink)s; }
QMenu::item:disabled { color: %(disabled)s; }
QMenu::separator { height: 1px; background: %(border)s; margin: 5px 8px; }
QToolTip { background: %(elevated)s; color: %(ink)s; padding: 2px 4px; border: 1px solid %(border)s; }
#segments { background: %(row)s; border: 1px solid %(glass_edge)s; border-radius: 11px; }
QPushButton#segment, QPushButton#preferenceTab {
    background: transparent; color: %(secondary)s; border: 1px solid transparent;
    border-radius: 7px; min-height: 28px; padding: 0 11px;
}
QPushButton#preferenceTab { text-align: left; min-height: 35px; }
QPushButton#segment:hover, QPushButton#preferenceTab:hover { background: %(hover)s; color: %(ink)s; }
QPushButton#segment:checked, QPushButton#preferenceTab:checked {
    background: %(on)s; color: white; border-color: %(on_edge)s;
}
QPushButton#segment:focus, QPushButton#preferenceTab:focus { border-color: %(focus)s; }
QCheckBox#preferenceSwitch::indicator { width: 40px; height: 22px; }
#preferenceLabel { font-size: 14px; font-weight: 600; }
#preferenceHeading { font-size: 16px; font-weight: 600; }
#preferenceDivider { background: %(hair)s; border: none; }
QTabBar { background: transparent; }
QTabBar::tab { padding: 7px 12px; color: %(secondary)s; border: none; border-bottom: 2px solid transparent; }
QTabBar::tab:focus { background: %(hover)s; border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:hover { color: %(ink)s; border-bottom-color: %(edge)s; }
QTabBar::tab:selected { color: %(info)s; border-bottom-color: %(focus)s; background: %(selection)s;
    border-top-left-radius: 7px; border-top-right-radius: 7px; }
QTabBar::tab:focus { color: %(ink)s; }
QScrollBar { background: transparent; margin: 0; }
QScrollBar:vertical { width: 11px; }
QScrollBar:horizontal { height: 11px; }
QScrollBar::handle { background: %(scroll)s; border-radius: 3px; margin: 2px; }
QScrollBar::handle:vertical { min-height: 24px; }
QScrollBar::handle:horizontal { min-width: 24px; }
QScrollBar::handle:hover { background: %(edge)s; }
QScrollBar::handle:pressed { background: %(focus)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QSplitter::handle { background: transparent; }
QSplitter::handle:hover { background: %(focus)s; }
QProgressBar { background: %(row)s; border: none; border-radius: 3px; color: %(ink)s; text-align: center; }
QProgressBar::chunk { background: %(live)s; border-radius: 3px; }
QPushButton:focus, QPushButton#subtle:focus, QToolButton:focus, QPushButton#tool:focus, QPushButton#link:focus, QComboBox:focus, QCheckBox:focus,
QRadioButton:focus, QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QAbstractSpinBox:focus,
QListView:focus, QListView#history:focus, QListView#selector:focus, QTreeView:focus, QTableView:focus, QScrollArea:focus { border-color: %(focus)s; }
QPlainTextEdit#entry:focus, QTextBrowser#prose:focus { border: none; }
"""
