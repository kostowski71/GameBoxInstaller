# Contributing / Współtworzenie

English and Polish contributions are welcome. GameBox Installer is independent of Lutris and licensed under [GPL-3.0-only](LICENSE).

- Start with a focused issue describing the problem, reproduction steps and environment. Check existing issues first.
- Create a branch, keep changes small, and explain why the change is needed. Do not submit copyrighted game files, proprietary binaries, downloaded runners, secrets or personal data.
- Run `bash scripts/test.sh` as a normal Linux user with Python 3.10+, PyYAML and standard GNU utilities installed. Tests isolate HOME; never use sudo for this script. See [developer notes](DEVELOPMENT.md).
- Test real GUI, Lutris and Wine behavior separately when relevant. Report untested cases explicitly. Use disposable prefixes and libraries for destructive tests.
- Maintain both interface languages and documentation where behavior changes. Preserve translation placeholders, existing copyright notices and third-party licenses. Explain any newly added dependency or externally sourced code, including its license and source.
- Review AI-assisted contributions yourself and disclose significant AI assistance and known limitations. Do not assume generated code is automatically original or compatible with all licenses.
- By submitting a contribution, confirm that you have the right to submit it under the project's GPLv3 license. Keep existing attribution intact.

## Po polsku

Zgłoszenia i poprawki mogą być po polsku lub angielsku. Opisz problem, wersję programu, system i kroki reprodukcji. Przed wysłaniem poprawki uruchom `bash scripts/test.sh` bez sudo, przetestuj odpowiednie funkcje na danych testowych i usuń dane osobowe z logów. Nie dołączaj gier, kluczy ani cudzych plików bez praw do ich rozpowszechniania. Zachowaj oznaczenia licencyjne i podaj źródła zapożyczonego kodu. W przypadku użycia AI samodzielnie zweryfikuj wynik. Zgłaszaj luki bezpieczeństwa zgodnie z [SECURITY.md](SECURITY.md).
