# openvps-cron-lint

أداة بتفحص ملف crontab قبل ما يتحط على السيرفر: عدد الحقول، قيمة برة المدى، نطاق مقلوب، step صفر، اسم شهر أو يوم مش معروف، و`@shortcut` مش موجود. وكمان بتنبّه على job شغال كل دقيقة وعلى job متكرر بالنسخة. بايثون 3 بدون مكتبات.

Checks a crontab before it reaches the server: the number of fields, a value outside its range, a reversed range, a zero step, an unknown month or day name, and an `@shortcut` that does not exist. It also flags a job running every single minute and the same job listed twice. Pure Python 3, no dependencies.

## التثبيت / Install

```bash
git clone https://github.com/OpenVPS/openvps-cron-lint.git
cd openvps-cron-lint
```

## الاستخدام / Usage

```bash
# افحص نسخة من الـ crontab
crontab -l > /tmp/cron.txt
python3 cron_lint.py /tmp/cron.txt

# JSON للماكينة
python3 cron_lint.py /tmp/cron.txt --json
```

مثال مخرجات / Example output:

```text
/tmp/cron.txt (12 jobs)
  line 1    HIGH   too-few-fields         no command after the 5 time fields
  line 2    HIGH   bad-field              hour value 25 is outside 0-23
  line 4    HIGH   bad-field              day of week value 9 is outside 0-7
  line 6    HIGH   bad-field              minute step is 0, which matches nothing
  line 7    HIGH   bad-field              minute range '5-1' is reversed
  line 12   HIGH   unknown-shortcut       @fortnightly is not a cron shortcut
  line 9    MEDIUM every-minute           this job runs every single minute
  line 11   LOW    duplicate-job          same schedule and command as line 10

summary: 6 high, 1 medium, 1 low
FAILED: 6 high findings
```

## إيه اللي بيتفحص / What it checks

- عدد الحقول: 5 حقول وقت + الأمر.
- كل حقل جوه مداه: دقيقة 0-59، ساعة 0-23، يوم الشهر 1-31، شهر 1-12، يوم الأسبوع 0-7.
- النطاقات مش مقلوبة (`5-1` خطأ)، والـ step مش صفر (`*/0`).
- أسماء الشهور والأيام بالإنجليزي (`jan`، `mon`)، وممكن تستخدمها في النطاق (`mon-fri`).
- `@reboot`, `@yearly`, `@annually`, `@monthly`, `@weekly`, `@daily`, `@midnight`, `@hourly` بس.
- job شغال كل دقيقة (medium)، وjob متكرر بنفس الجدول والأمر (low).

## الخيارات / Options

- `--fail-on high|any|none`: إمتى يفشل الأمر (الافتراضي high) / what fails the run.
- `--json`: مخرجات JSON / JSON output.

## أكواد الخروج / Exit codes

- `0`: مفيش findings على المستوى المطلوب / nothing at the chosen level.
- `1`: فيه findings بالخطورة المطلوبة / findings at the chosen severity.
- `2`: الملف مش مقروء / the file cannot be read.

## قبل ما تحطه / Before you install it

```bash
python3 cron_lint.py /tmp/cron.txt || { echo "crontab has mistakes, not installing"; exit 1; }
```

## ملاحظات / Notes

سطور المتغيرات زي `MAILTO=` و`PATH=` بتتخطى، وسطور التعليقات كذلك. الأداة بتتأكد من الصيغة بس، مش من إن الأمر نفسه موجود على السيرفر، فلو عايز تتأكد من المسار اعمله `test -x` في السكربت.

Variable lines such as `MAILTO=` and `PATH=` are skipped, and so are comments. The tool checks the syntax only, not that the command exists on the box; if the path matters, check it with `test -x` in the script.

## الترخيص / License

MIT
