"""Starts the interface in a window, with --browser in the browser, or with --agent the background process."""

import sys


def main() -> int:
    if '--agent' in sys.argv[1:]:
        from autopilot_next.agent.process import main as agent

        return agent()
    if '--self-check' in sys.argv[1:]:
        from autopilot_next.self_check import main as check

        return check(sys.argv[sys.argv.index('--self-check') + 1 :])
    if '--classic' in sys.argv[1:]:
        # The first interface, made with Qt. It gets no new features.
        from autopilot_next.ui.main import main as window

        return window()
    if '--extensions' in sys.argv[1:]:
        from autopilot_next.extensions.kit import main as kit

        return kit(sys.argv[sys.argv.index('--extensions') + 1 :])
    from autopilot_next.server.main import main as web

    return web(sys.argv[1:])


if __name__ == '__main__':
    sys.exit(main())
