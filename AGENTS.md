# Chimera source repository

Keep the Python engine in `engine/chimera_engine/` and the installed instructions in `.agents/skills/chimera/`. Use `tools/chimera.py` from source. Test installation in a separate temporary project.

Before release, run `python3 -B -m unittest discover -s tests` and `python3 package.py`. Run `python3 evals/demo34.py ../chimera-3.4.0.zip` to test the packaged workflow. The live model trials in `evals/` consume tokens. Run them only when requested.

Keep local work history, private inputs and raw model sessions out of Git. Obtain explicit authorization before pushing or publishing.
