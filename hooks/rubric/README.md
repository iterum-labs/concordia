# Rubrics

The `prompt`-type hooks in `hooks.json` carry these rubrics inline (prompt hooks cannot read files). The files
here are the editable source; after changing one, paste its text into the matching `prompt` field. Rubrics are
advisory by default (`engine.yaml: rubric.blocking_default: false`): they raise the quality of frames and plans,
they never approve anything.
