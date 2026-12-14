// User-facing error messages in the UI language (correction #1).
// Backend validation strings / error codes are never shown raw in fa mode.
type Lang = 'fa' | 'en';

const MESSAGES: Record<string, { fa: string; en: string }> = {
  'term value must be 1-80 characters': {
    fa: 'نام اصطلاح باید بین ۱ تا ۸۰ نویسه باشد.',
    en: 'Term name must be 1–80 characters.' },
  'term already exists': {
    fa: 'این اصطلاح از قبل هست.', en: 'That term already exists.' },
  'target term already exists; use merge': {
    fa: 'اصطلاح مقصد از قبل هست؛ از ادغام استفاده کن.',
    en: 'Target term already exists; use merge.' },
  'cannot merge a term into itself': {
    fa: 'اصطلاح را نمی‌شود در خودش ادغام کرد.',
    en: 'A term cannot be merged into itself.' },
  'a synonym set needs at least two terms': {
    fa: 'برای مترادف دست‌کم دو واژه لازم است، با ویرگول جدا کن.',
    en: 'A synonym set needs at least two terms, comma separated.' },
  'value must not be empty': {
    fa: 'این فیلد نباید خالی باشد.', en: 'This field must not be empty.' },
  'library path must be absolute': {
    fa: 'مسیر کامل پوشه را وارد کن، یا با پنجره‌ی ویندوز انتخابش کن.',
    en: 'Enter the full folder path, or pick it with the Windows dialog.' },
  'library path is not an existing directory': {
    fa: 'چنین پوشه‌ای روی این سیستم پیدا نشد.',
    en: 'That folder was not found on this computer.' },
  'managed_subdir must be a single folder name': {
    fa: 'نام پوشه‌ی مدیریت‌شده باید یک نام ساده باشد.',
    en: 'Managed folder must be a single folder name.' },
  'managed_subdir must not be an excluded/hidden folder': {
    fa: 'این نام برای پوشه‌ی مدیریت‌شده مجاز نیست.',
    en: 'That managed-folder name is not allowed.' },
  'managed folder escapes library root': {
    fa: 'پوشه‌ی مدیریت‌شده بیرون از کتابخانه است.',
    en: 'Managed folder escapes the library root.' },
  'native folder picker disabled': {
    fa: 'پنجره‌ی انتخاب پوشه در دسترس نیست؛ مسیر را دستی وارد کن.',
    en: 'Folder picker unavailable; type the path instead.' },
  'library not found': { fa: 'کتابخانه پیدا نشد.', en: 'Library not found.' },
  'document not found': { fa: 'سند پیدا نشد.', en: 'Document not found.' },
  'not found': { fa: 'پیدا نشد.', en: 'Not found.' },
  'file missing on disk': {
    fa: 'فایل روی دیسک پیدا نشد.', en: 'File missing on disk.' },
  'only Markdown documents can be opened': {
    fa: 'فقط سند مارک‌داون باز می‌شود.', en: 'Only Markdown documents can be opened.' },
  'path escapes library root': {
    fa: 'مسیر بیرون از کتابخانه است.', en: 'Path escapes the library root.' },
  'action not allowed': { fa: 'این کار مجاز نیست.', en: 'Action not allowed.' },
  'missing or invalid token': {
    fa: 'نشست برنامه تازه شده؛ صفحه را یک بار بازخوانی کن.',
    en: 'Session refreshed; reload the page once.' },
  'forbidden host': { fa: 'دسترسی مجاز نیست.', en: 'Forbidden.' },
  'forbidden origin': { fa: 'دسترسی مجاز نیست.', en: 'Forbidden.' },
  'shutdown is only available in the packaged launcher': {
    fa: 'بستن برنامه فقط از نسخه‌ی exe ممکن است.',
    en: 'Shutdown is only available in the packaged app.' },
  internal_error: {
    fa: 'خطای داخلی رخ داد؛ در بخش عیب‌یابی ثبت شد.',
    en: 'Internal error; recorded in Diagnostics.' },
  // structured error codes from operations/backup
  file_exists: { fa: 'فایلی با این نام از قبل هست؛ بازنویسی نشد.',
    en: 'A file with that name already exists; nothing overwritten.' },
  destination_exists: { fa: 'مقصد از قبل هست؛ بازنویسی نشد.',
    en: 'Destination already exists; nothing overwritten.' },
  invalid_filename: { fa: 'نام فایل معتبر نیست.', en: 'Invalid filename.' },
  invalid_folder: { fa: 'پوشه‌ی مقصد معتبر نیست.', en: 'Invalid destination folder.' },
  invalid_extension: { fa: 'فقط فایل مارک‌داون (.md) پذیرفته می‌شود.',
    en: 'Only Markdown files (.md) are accepted.' },
  content_too_large: { fa: 'محتوا بیش از حد بزرگ است.', en: 'Content is too large.' },
  file_too_large_to_edit: { fa: 'فایل برای ویرایش بیش از حد بزرگ است.',
    en: 'File is too large to edit.' },
  undecodable_file: { fa: 'فایل خوانا نیست.', en: 'File could not be decoded.' },
  external_change_conflict: {
    fa: 'فایل بیرون از برنامه تغییر کرده؛ اول تعارض را حل کن.',
    en: 'File changed outside the app; resolve the conflict first.' },
  frontmatter_too_large: { fa: 'فرانت‌متر بیش از حد بزرگ است.',
    en: 'Frontmatter is too large.' },
  frontmatter_yaml_error: { fa: 'فرانت‌متر سند خراب است و دست نخورد.',
    en: 'Document frontmatter is broken and was left untouched.' },
  confirmation_required: { fa: 'اول تأیید کن.', en: 'Confirmation required.' },
  already_trashed: { fa: 'سند از قبل در سطل بازیابی است.', en: 'Already in trash.' },
  not_archived: { fa: 'سند بایگانی نشده است.', en: 'Document is not archived.' },
  not_active: { fa: 'سند فعال نیست.', en: 'Document is not active.' },
  backup_not_found: { fa: 'بکاپ پیدا نشد.', en: 'Backup not found.' },
  backup_verification_failed: { fa: 'بررسی هش بکاپ رد شد؛ بازیابی انجام نشد.',
    en: 'Backup hash verification failed; restore refused.' },
  destination_must_be_absolute: { fa: 'مسیر مقصد باید کامل باشد.',
    en: 'Destination must be a full path.' },
  interval_out_of_range: { fa: 'فاصله‌ی بکاپ معتبر نیست.', en: 'Backup interval out of range.' },
  retention_out_of_range: { fa: 'تعداد نگهداری بکاپ معتبر نیست.',
    en: 'Backup retention out of range.' },
  nothing_selected_to_restore: { fa: 'برای بازیابی چیزی انتخاب نشده.',
    en: 'Nothing selected to restore.' },
  unknown_conflict_policy: { fa: 'سیاست تعارض معتبر نیست.',
    en: 'Unknown conflict policy.' },
  document_not_found: { fa: 'سند پیدا نشد.', en: 'Document not found.' },
  library_not_found: { fa: 'کتابخانه پیدا نشد.', en: 'Library not found.' },
  file_missing: { fa: 'فایل روی دیسک پیدا نشد.', en: 'File missing on disk.' },
  trash_item_not_found: { fa: 'مورد سطل بازیابی پیدا نشد.', en: 'Trash item not found.' },
  recovery_copy_not_found: { fa: 'نسخه‌ی بازیابی پیدا نشد.', en: 'Recovery copy not found.' },
};

const PATTERNS: [RegExp, { fa: string; en: string }][] = [
  [/native folder picker unavailable/, {
    fa: 'پنجره‌ی انتخاب پوشه در دسترس نیست؛ مسیر را دستی وارد کن.',
    en: 'Folder picker unavailable; type the path instead.' }],
  [/term is used by \d+ document/, {
    fa: 'این اصطلاح روی سندها استفاده شده؛ اول مقصد انتقال را انتخاب کن.',
    en: 'Term is used by documents; choose a reassignment target first.' }],
  [/unknown .*dimension/, {
    fa: 'بُعد طبقه‌بندی شناخته نشد.', en: 'Unknown classification dimension.' }],
  [/^not found:/, { fa: 'پیدا نشد.', en: 'Not found.' }],
  [/could not open/, {
    fa: 'باز کردن فایل ممکن نشد.', en: 'Could not open the file.' }],
  [/^HTTP 4\d\d$/, {
    fa: 'درخواست پذیرفته نشد؛ ورودی‌ها را بررسی کن.',
    en: 'Request was rejected; check the inputs.' }],
  [/^HTTP 5\d\d$/, {
    fa: 'خطای داخلی رخ داد؛ دوباره تلاش کن.',
    en: 'Internal error; try again.' }],
  [/Failed to fetch|NetworkError|Load failed/, {
    fa: 'ارتباط با برنامه قطع شد؛ مطمئن شو برنامه در حال اجراست.',
    en: 'Lost connection to the app; make sure it is running.' }],
];

export function friendlyError(e: any, lang: Lang): string {
  const raw: string =
    (typeof e?.detail === 'string' ? e.detail : e?.detail?.error) ??
    e?.message ?? String(e ?? '');
  const msg = raw.trim();
  const exact = MESSAGES[msg];
  if (exact) return exact[lang];
  for (const [re, text] of PATTERNS) if (re.test(msg)) return text[lang];
  if (lang === 'en' && msg) return msg;
  // fa mode: never surface a raw English validation string.
  return 'خطایی رخ داد؛ دوباره تلاش کن.';
}
