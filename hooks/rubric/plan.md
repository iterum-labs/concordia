Set ok=false only for:
1. a task whose acceptance test is not a concrete name or path;
2. a task that could not leave the test suite green on its own (it depends on a later task's code);
3. two tracks whose file sets overlap;
4. a task larger than one day;
5. a task marked tier judgment that involves no choice the design left open.
Quote the task ids. Do not judge ordering preferences.
