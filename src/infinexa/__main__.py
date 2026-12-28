"""Starts the interface in a window, with --browser in the browser, or with --agent the background process."""

import sys


def main() -> int:
    if sys.argv[1:2] == ['--apart']:
        from infinexa.kernel.itself import command
        from infinexa.kernel.programs import pass_on

        return pass_on(command(*sys.argv[2:]))
    if sys.argv[1:2] == ['--guard']:
        from infinexa.agent.guard import main as guard

        return guard(sys.argv[2:])
    if sys.argv[1:2] == ['--data-for']:
        from infinexa.persistence.copies import main as go_back

        return go_back(sys.argv[2:])
    if '--agent' in sys.argv[1:]:
        from infinexa.agent.process import main as agent

        return agent()
    if '--self-check' in sys.argv[1:]:
        from infinexa.self_check import main as check

        return check(sys.argv[sys.argv.index('--self-check') + 1 :])
    if '--classic' in sys.argv[1:]:
        # The first interface, made with Qt. It gets no new features.
        from infinexa.ui.main import main as window

        return window()
    if '--extensions' in sys.argv[1:]:
        from infinexa.extensions.kit import main as kit

        return kit(sys.argv[sys.argv.index('--extensions') + 1 :])
    from infinexa.server.main import main as web

    return web(sys.argv[1:])


if __name__ == '__main__':
    sys.exit(main())
