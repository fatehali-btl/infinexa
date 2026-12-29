---
name: fix-fault
description: Repair a fault of Infinexa at its cause. Use for every BUG task, a failed test or check, and unexpected behaviour, before anything is changed.
---

# Repair a fault

1. **See it.** Get the exact input, result and message. Make it happen with the smallest steps, in a temporary `INFINEXA_HOME`. Does it not happen, collect evidence and do not guess.
2. **Did it work once?** `git log -S` on the words or the function, then compare with the commit that changed it. What was meant to happen is in its test and in the documents.
3. **Cause.** Follow the wrong value back to where it is born. Name the cause in one sentence, and prove it with a look at the state or an experiment that could show the opposite. One thing at a time.
4. **Test first.** Write the test that fails for this cause. A time that is waited for is no test; wait for a state.
5. **Repair** at the cause, as small as possible. Search for the same mistake elsewhere: a second place is a finding or a task.
6. **Check** the new test, the tests of this part, then all before the commit.
7. Did two tries of the same kind not help, stop and ask the owner of the file or, for a risk, a stronger model with everything that is known. After three: `task.py block`.

Only the test was wrong? Then repair the test without making it weaker, and say so.
