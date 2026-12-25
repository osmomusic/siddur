#!/usr/bin/env python3
"""בונה דף נחיתה נפרד לכל תפילה ולכל פרק תהילים (לקידום אורגני).
הרצה מתוך שורש המאגר, כששרת מקומי מגיש אותו:  python3 -m http.server 8765 &  ;  python3 tools/build_seo.py
"""
import asyncio, html, json, os, re, shutil, sys, urllib.parse, datetime
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://siddurchabad.co.il'
TODAY = datetime.date.today().isoformat()
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')

# id -> (slug, h1, title, description, [search phrases])
ITEMS = {
 'hashkama': ('סדר-השכמת-הבוקר', 'סדר השכמת הבוקר – מודה אני וברכות השחר', 'סדר השכמת הבוקר: מודה אני וברכות השחר | נוסח חב״ד',
   'סדר השכמת הבוקר בנוסח חב״ד, מנוקד: מודה אני, נטילת ידיים, אשר יצר, אלהי נשמה, ברכות השחר, ברכות התורה, טלית ותפילין. עם הקראה בקול.',
   ['מודה אני', 'נטילת ידיים של שחרית', 'אשר יצר', 'אלהי נשמה', 'ברכות השחר', 'ברכות התורה']),
 'shacharit': ('תפילת-שחרית', 'תפילת שחרית לימות החול – נוסח חב״ד', 'תפילת שחרית מנוקדת – נוסח חב״ד (האר״י) | עם הקראה',
   'תפילת שחרית המלאה לימות החול בנוסח חב״ד (נוסח האר״י), מנוקדת: ברוך שאמר, אשרי, ישתבח, קריאת שמע, שמונה עשרה ועלינו לשבח. עם הקראה בקול.',
   ['תפילת שחרית', 'שחרית נוסח חב״ד', 'שחרית נוסח האר״י', 'סידור תהלת ה׳ שחרית', 'תפילת שחרית מנוקדת']),
 'tefillin': ('הנחת-תפילין', 'הנחת תפילין – הברכות וקריאת שמע', 'הנחת תפילין: ברכות וקריאת שמע | נוסח חב״ד מנוקד',
   'סדר הנחת תפילין בנוסח חב״ד: ברכת תפילין של יד, תפילין של ראש וקריאת שמע מנוקדת עד „אמת”. מתאים למתחילים, עם הקראה בקול.',
   ['ברכת הנחת תפילין', 'איך מניחים תפילין', 'ברכה על תפילין של יד', 'תפילין של ראש', 'קריאת שמע עם תפילין']),
 'mincha': ('תפילת-מנחה', 'תפילת מנחה לימות החול – נוסח חב״ד', 'תפילת מנחה מנוקדת – נוסח חב״ד | אשרי, עמידה ועלינו',
   'תפילת מנחה לימות החול בנוסח חב״ד, מנוקדת: אשרי, שמונה עשרה ועלינו לשבח. לקריאה נוחה בטלפון ועם הקראה בקול.',
   ['תפילת מנחה', 'מנחה נוסח חב״ד', 'מנחה מנוקדת', 'אשרי יושבי ביתך', 'שמונה עשרה של מנחה']),
 'maariv': ('תפילת-ערבית', 'תפילת ערבית לימות החול – נוסח חב״ד', 'תפילת ערבית (מעריב) מנוקדת – נוסח חב״ד | עם הקראה',
   'תפילת ערבית לימות החול בנוסח חב״ד, מנוקדת: ברכות קריאת שמע, קריאת שמע, השכיבנו, שמונה עשרה ועלינו לשבח. עם הקראה בקול.',
   ['תפילת ערבית', 'מעריב', 'ערבית נוסח חב״ד', 'תפילת ערבית מנוקדת', 'השכיבנו']),
 'bedtime': ('קריאת-שמע-שעל-המיטה', 'קריאת שמע שעל המיטה – נוסח חב״ד', 'קריאת שמע שעל המיטה מנוקדת – נוסח חב״ד | עם הקראה',
   'קריאת שמע שעל המיטה בנוסח חב״ד, מנוקדת ונוחה לקריאה לפני השינה, עם הקראה בקול.',
   ['קריאת שמע על המיטה', 'קריאת שמע לפני השינה', 'שמע ישראל לפני השינה', 'ברכת המפיל']),
 'minchaerevshabbat': ('מנחה-לערב-שבת', 'מנחה לערב שבת – הודו ופתח אליהו', 'מנחה לערב שבת: הודו ופתח אליהו | נוסח חב״ד מנוקד',
   'מה אומרים לפני מנחה בערב שבת בנוסח חב״ד: „הודו” ו„פתח אליהו”, מנוקד ועם הקראה בקול.',
   ['פתח אליהו', 'הודו לה׳ ערב שבת', 'מנחה ערב שבת חב״ד']),
 'candles': ('הדלקת-נרות-שבת', 'סדר הדלקת נרות שבת – הברכה', 'ברכת הדלקת נרות שבת מנוקדת | נוסח חב״ד',
   'סדר הדלקת נרות שבת בנוסח חב״ד: איך מדליקים ומה מברכים – „להדליק נר של שבת קודש”, מנוקד ועם הקראה בקול.',
   ['ברכת הדלקת נרות שבת', 'הדלקת נרות שבת ברכה', 'להדליק נר של שבת קודש', 'איך מדליקים נרות שבת']),
 'nishmat': ('נשמת-כל-חי', 'נשמת כל חי – תפילה מנוקדת', 'נשמת כל חי – התפילה המלאה מנוקדת | נוסח חב״ד',
   'תפילת „נשמת כל חי” המלאה, מנוקדת, בנוסח חב״ד – מתוך שחרית לשבת ויום טוב. לקריאה נוחה ועם הקראה בקול.',
   ['נשמת כל חי', 'תפילת נשמת כל חי', 'נשמת כל חי מנוקד', 'נשמת כל חי נוסח חב״ד']),
 'havdalah': ('הבדלה', 'סדר הבדלה למוצאי שבת – נוסח חב״ד', 'הבדלה למוצאי שבת מנוקדת – סדר הברכות | נוסח חב״ד',
   'סדר הבדלה למוצאי שבת בנוסח חב״ד, מנוקד: הנה אל ישועתי, ברכת היין, הבשמים, מאורי האש והמבדיל. עם הקראה בקול.',
   ['הבדלה', 'סדר הבדלה', 'הבדלה למוצאי שבת', 'ברכות ההבדלה', 'המבדיל בין קודש לחול']),
 'lagbaomer': ('לג-בעומר', 'ל״ג בעומר – שירים וספירת העומר', 'ל״ג בעומר: שירים וספירת העומר ליום ל״ג | סידור חב״ד',
   'לל״ג בעומר: שירים לכבוד רבי שמעון בר יוחאי וספירת העומר ליום ל״ג, מנוקד ועם הקראה בקול.',
   ['ל״ג בעומר', 'בר יוחאי', 'ספירת העומר ל״ג בעומר']),
 'lulav': ('נטילת-לולב', 'סדר נטילת לולב – הברכה והנענועים', 'ברכת נטילת לולב וסדר הנענועים | נוסח חב״ד מנוקד',
   'סדר נטילת לולב בנוסח חב״ד: ברכת „על נטילת לולב”, שהחיינו וסדר הנענועים, מנוקד ועם הקראה בקול.',
   ['ברכת לולב', 'על נטילת לולב', 'נענועי הלולב', 'ברכת ארבעת המינים']),
 'roshchodesh': ('ראש-חודש', 'תפילות לראש חודש – יעלה ויבוא וחצי הלל', 'ראש חודש: יעלה ויבוא וחצי הלל | נוסח חב״ד מנוקד',
   'תפילות ראש חודש בנוסח חב״ד: „יעלה ויבוא” וחצי הלל, מנוקד ועם הקראה בקול.',
   ['יעלה ויבוא', 'חצי הלל', 'הלל ראש חודש', 'תפילת ראש חודש']),
 'regalim': ('שלש-רגלים', 'לשלש רגלים – נרות יום טוב והלל שלם', 'שלש רגלים: הדלקת נרות יום טוב והלל שלם | נוסח חב״ד',
   'לשלש רגלים בנוסח חב״ד: ברכת הדלקת נרות יום טוב, יעלה ויבוא והלל שלם, מנוקד ועם הקראה בקול.',
   ['הלל שלם', 'הדלקת נרות יום טוב', 'ברכת נרות חג', 'יעלה ויבוא']),
 'nisan': ('ברכת-האילנות', 'חודש ניסן – ברכת האילנות', 'ברכת האילנות מנוקדת – חודש ניסן | נוסח חב״ד',
   'ברכת האילנות שמברכים בחודש ניסן, מנוקדת ובנוסח חב״ד, עם הקראה בקול.',
   ['ברכת האילנות', 'ברכת האילנות נוסח', 'ברכת האילנות מנוקד', 'חודש ניסן']),
 'haggadah': ('הגדה-של-פסח', 'הגדה של פסח – סימני הסדר ומה נשתנה', 'הגדה של פסח: סימני הסדר ומה נשתנה | נוסח חב״ד',
   'מתוך ההגדה של פסח בנוסח חב״ד: סימני הסדר (קדש ורחץ) ו„מה נשתנה”, מנוקד ועם הקראה בקול.',
   ['הגדה של פסח', 'מה נשתנה', 'סימני הסדר', 'קדש ורחץ']),
 'sukkot': ('ברכת-לישב-בסוכה', 'סוכות – ברכת לישב בסוכה', 'ברכת לישב בסוכה מנוקדת | נוסח חב״ד',
   'ברכת „לישב בסוכה” לחג הסוכות, מנוקדת ובנוסח חב״ד, עם הקראה בקול.',
   ['ברכת לישב בסוכה', 'ברכת הסוכה', 'לישב בסוכה']),
 'simchattorah': ('שמחת-תורה', 'שמחת תורה – הקפות', 'שמחת תורה: סדר ההקפות | נוסח חב״ד מנוקד',
   'לשמחת תורה בנוסח חב״ד: סדר ההקפות, מנוקד ועם הקראה בקול.',
   ['הקפות', 'שמחת תורה', 'סדר הקפות']),
 'shavuot': ('שבועות', 'חג השבועות – הדלקת נרות יום טוב', 'חג השבועות: הדלקת נרות יום טוב | נוסח חב״ד',
   'לחג השבועות בנוסח חב״ד: ברכת הדלקת נרות יום טוב, מנוקד ועם הקראה בקול.',
   ['חג השבועות', 'הדלקת נרות שבועות']),
 'yotzrot': ('יוצרות', 'יוצרות – פיוטים לשבתות מיוחדות', 'יוצרות: פיוטים לשבתות מיוחדות | סידור חב״ד',
   'יוצרות – פיוטים הנאמרים בשבתות מיוחדות, מתוך סידור תהלת ה׳ בנוסח חב״ד.',
   ['יוצרות', 'פיוטים לשבת']),
 'chanukah': ('הדלקת-נרות-חנוכה', 'חנוכה – ברכות הדלקת הנרות ועל הניסים', 'ברכות הדלקת נרות חנוכה ועל הניסים | נוסח חב״ד מנוקד',
   'סדר הדלקת נרות חנוכה בנוסח חב״ד: שלוש הברכות, „הנרות הללו” ו„על הניסים”, מנוקד ועם הקראה בקול.',
   ['ברכות הדלקת נרות חנוכה', 'הנרות הללו', 'על הניסים חנוכה', 'סדר הדלקת נרות חנוכה']),
 'purim': ('פורים', 'פורים – ברכות המגילה, שושנת יעקב ועל הניסים', 'פורים: ברכות המגילה ועל הניסים | נוסח חב״ד מנוקד',
   'לפורים בנוסח חב״ד: ברכות קריאת המגילה, „שושנת יעקב” ו„על הניסים”, מנוקד ועם הקראה בקול.',
   ['ברכות המגילה', 'שושנת יעקב', 'על הניסים פורים']),
 'fasts': ('תעניות', 'תעניות ואבלות – עננו ונחם', 'תעניות: תפילת עננו ונחם | נוסח חב״ד מנוקד',
   'תוספות התפילה לימי תענית בנוסח חב״ד: „עננו” ו„נחם”, מנוקד ועם הקראה בקול.',
   ['תפילת עננו', 'נחם תשעה באב', 'תפילות לתענית']),
 'food': ('ברכות-הנהנין', 'מה מברכים? ברכות הנהנין וברכה אחרונה', 'מה מברכים על כל מאכל? ברכות הנהנין | נוסח חב״ד',
   'מה מברכים לפני האכילה ואחריה: המוציא, מזונות, הגפן, העץ, האדמה ושהכל, וברכה אחרונה „בורא נפשות”. מנוקד ועם הקראה בקול.',
   ['מה מברכים', 'ברכות הנהנין', 'ברכת שהכל', 'בורא פרי העץ', 'בורא נפשות', 'ברכה אחרונה']),
 'shir': ('שיר-המעלות', 'שיר המעלות – וחמישה עשר שירי המעלות', 'שיר המעלות לפני ברכת המזון ו-15 שירי המעלות | מנוקד',
   '„שיר המעלות בשוב ה׳” שלפני ברכת המזון, וכל חמישה עשר שירי המעלות (תהילים ק״כ–קל״ד), מנוקד ועם הקראה בקול.',
   ['שיר המעלות', 'שיר המעלות בשוב ה׳', 'חמישה עשר שירי המעלות', 'שיר המעלות לפני ברכת המזון']),
 'bentch': ('ברכת-המזון', 'ברכת המזון – נוסח חב״ד', 'ברכת המזון מנוקדת – נוסח חב״ד (האר״י) | עם הקראה',
   'ברכת המזון המלאה בנוסח חב״ד, מנוקדת: כולל זימון, „רצה” לשבת ו„יעלה ויבוא”. לקריאה נוחה בטלפון ועם הקראה בקול.',
   ['ברכת המזון', 'ברכת המזון נוסח חב״ד', 'ברכת המזון מנוקד', 'ברכת המזון נוסח האר״י', 'זימון', 'ברכת המזון לקריאה']),
 'meein': ('ברכה-מעין-שלוש', 'ברכה מעין שלוש – על המחיה, על הגפן, על העץ', 'על המחיה – ברכה מעין שלוש מנוקדת | נוסח חב״ד',
   'ברכה מעין שלוש בנוסח חב״ד, מנוקדת: „על המחיה”, „על הגפן” ו„על העץ”. לקריאה נוחה ועם הקראה בקול.',
   ['על המחיה', 'ברכה מעין שלוש', 'ברכה אחרונה', 'על הגפן', 'על העץ', 'על המחיה נוסח חב״ד']),
 'sight': ('ברכות-הראייה-והריח', 'ברכות הראייה והריח', 'ברכות הראייה והריח: רעמים, ברקים, קשת, ים ובשמים',
   'ברכות הראייה והריח בנוסח חב״ד, מנוקד: ברכה על רעמים וברקים, על הקשת, על הים, על אילנות מלבלבים ועל בשמים.',
   ['ברכה על רעמים', 'ברכה על ברקים', 'ברכת הקשת', 'ברכה על הים', 'ברכת הבשמים']),
 'special': ('שהחיינו-הגומל-תפילת-הדרך', 'ברכות מיוחדות – שהחיינו, הגומל ותפילת הדרך', 'תפילת הדרך, ברכת הגומל ושהחיינו | נוסח חב״ד מנוקד',
   'ברכות מיוחדות בנוסח חב״ד, מנוקד: תפילת הדרך, ברכת הגומל וברכת שהחיינו. לקריאה נוחה ועם הקראה בקול.',
   ['תפילת הדרך', 'ברכת הגומל', 'ברכת שהחיינו', 'תפילת הדרך נוסח חב״ד']),
}
# (item id, part title) -> (slug, h1, title, description, [phrases])
PARTS = {
 ('hashkama', 'מודה אני ונטילת ידיים'): ('מודה-אני', 'מודה אני ונטילת ידיים', 'מודה אני לפניך – מנוקד, עם נטילת ידיים | נוסח חב״ד',
   '„מודה אני לפניך” וברכת „על נטילת ידיים” של הבוקר, מנוקד ובנוסח חב״ד, עם הקראה בקול.', ['מודה אני', 'מודה אני לפניך', 'נטילת ידיים שחרית', 'על נטילת ידיים']),
 ('hashkama', 'אשר יצר'): ('אשר-יצר', 'ברכת אשר יצר', 'ברכת אשר יצר מנוקדת | נוסח חב״ד',
   'ברכת „אשר יצר” שאומרים אחרי היציאה מהשירותים, מנוקדת ובנוסח חב״ד, עם הקראה בקול.', ['אשר יצר', 'ברכת אשר יצר', 'אשר יצר מנוקד', 'ברכה אחרי שירותים']),
 ('hashkama', 'אלהי נשמה'): ('אלהי-נשמה', 'אלהי נשמה', 'אלהי נשמה שנתת בי – מנוקד | נוסח חב״ד',
   'ברכת „אלהי נשמה שנתת בי טהורה היא”, מנוקדת ובנוסח חב״ד, עם הקראה בקול.', ['אלהי נשמה', 'אלוקי נשמה', 'אלהי נשמה שנתת בי']),
 ('hashkama', 'ברכות השחר'): ('ברכות-השחר', 'ברכות השחר', 'ברכות השחר מנוקדות | נוסח חב״ד',
   'ברכות השחר המלאות בנוסח חב״ד, מנוקדות ונוחות לקריאה, עם הקראה בקול.', ['ברכות השחר', 'ברכות השחר נוסח חב״ד', 'ברכות השחר מנוקד']),
 ('hashkama', 'ברכות התורה'): ('ברכות-התורה', 'ברכות התורה', 'ברכות התורה מנוקדות | נוסח חב״ד',
   'ברכות התורה שאומרים בבוקר, מנוקדות ובנוסח חב״ד, עם הקראה בקול.', ['ברכות התורה', 'ברכת התורה', 'לעסוק בדברי תורה']),
 ('hashkama', 'טלית'): ('ברכת-הטלית', 'ברכת הטלית', 'ברכת הטלית – להתעטף בציצית | נוסח חב״ד מנוקד',
   'סדר עטיפת הטלית וברכת „להתעטף בציצית”, מנוקד ובנוסח חב״ד, עם הקראה בקול.', ['ברכת הטלית', 'להתעטף בציצית', 'ברכה על טלית']),
 ('shacharit', 'ברוך שאמר'): ('ברוך-שאמר', 'ברוך שאמר', 'ברוך שאמר והיה העולם – מנוקד | נוסח חב״ד',
   '„ברוך שאמר והיה העולם” – פתיחת פסוקי דזמרה, מנוקד ובנוסח חב״ד, עם הקראה בקול.', ['ברוך שאמר', 'פסוקי דזמרה']),
 ('shacharit', 'אשרי'): ('אשרי', 'אשרי יושבי ביתך', 'אשרי יושבי ביתך (תהילה לדוד) – מנוקד | נוסח חב״ד',
   '„אשרי יושבי ביתך” – תהילה לדוד, מנוקד ובנוסח חב״ד, עם הקראה בקול.', ['אשרי יושבי ביתך', 'תהילה לדוד', 'אשרי מנוקד']),
 ('shacharit', 'ישתבח'): ('ישתבח', 'ישתבח שמך', 'ישתבח שמך לעד – מנוקד | נוסח חב״ד',
   'ברכת „ישתבח שמך לעד מלכנו” – חתימת פסוקי דזמרה, מנוקד ובנוסח חב״ד.', ['ישתבח', 'ישתבח שמך']),
 ('shacharit', 'קריאת שמע'): ('קריאת-שמע', 'קריאת שמע', 'קריאת שמע מנוקדת – שמע ישראל, ואהבת | נוסח חב״ד',
   'קריאת שמע המלאה, מנוקדת: „שמע ישראל”, „ואהבת”, „והיה אם שמוע” ו„ויאמר”. בנוסח חב״ד ועם הקראה בקול.', ['קריאת שמע', 'שמע ישראל', 'ואהבת', 'והיה אם שמוע', 'קריאת שמע מנוקד']),
 ('shacharit', 'שמונה עשרה'): ('תפילת-שמונה-עשרה', 'תפילת שמונה עשרה (עמידה)', 'תפילת שמונה עשרה (עמידה) מנוקדת | נוסח חב״ד',
   'תפילת שמונה עשרה – תפילת העמידה לימות החול, מנוקדת ובנוסח חב״ד (נוסח האר״י), עם הקראה בקול.', ['שמונה עשרה', 'תפילת העמידה', 'תפילת עמידה מנוקדת', 'שמונה עשרה נוסח חב״ד']),
 ('shacharit', 'עלינו לשבח'): ('עלינו-לשבח', 'עלינו לשבח', 'עלינו לשבח מנוקד | נוסח חב״ד',
   'תפילת „עלינו לשבח לאדון הכל”, מנוקדת ובנוסח חב״ד, עם הקראה בקול.', ['עלינו לשבח', 'עלינו לשבח מנוקד']),
}
POPULAR = ['ברכת-המזון', 'קריאת-שמע', 'אשר-יצר', 'מודה-אני', 'תפילת-שחרית', 'הנחת-תפילין', 'ברכה-מעין-שלוש', 'שהחיינו-הגומל-תפילת-הדרך', 'קריאת-שמע-שעל-המיטה', 'הבדלה']

e = lambda s: html.escape(s, quote=True)
enc = lambda p: urllib.parse.quote(p, safe='/')
NIK = re.compile(r'[\u0591-\u05C7]')
plain = lambda s: re.sub(r'(^|\s)([ובלכמש]?)יהוה', r'\1\2ה׳', NIK.sub('', s.replace('־', ' ')))

CSS = r'''
@font-face{font-family:"Noto Sans Hebrew";src:url("/fonts/noto-sans-hebrew.woff2") format("woff2");font-weight:100 900;font-display:swap;unicode-range:U+0307-0308,U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F}
@font-face{font-family:"Outfit";src:url("/fonts/outfit.woff2") format("woff2");font-weight:100 900;font-display:swap;unicode-range:U+0000-00FF,U+2000-206F}
@font-face{font-family:"Taamey Frank";src:url("/fonts/TaameyFrankCLM-Medium.ttf") format("truetype");font-weight:400 600;font-display:swap}
@font-face{font-family:"Taamey Frank";src:url("/fonts/TaameyFrankCLM-Bold.ttf") format("truetype");font-weight:700 900;font-display:swap}
:root{--bg1:#eef1fa;--bg2:#f7f8fc;--card:#fff;--ink:#0b1533;--muted:#5b6785;--pri:#1e3a9e;--pri2:#4f6ef7;--gold:#e9c46a;--line:rgba(15,30,80,.1);--tint:rgba(53,88,224,.08);--tint2:rgba(53,88,224,.15);--fs:24px;--sh:0 2px 4px rgba(11,21,51,.04),0 22px 44px -18px rgba(11,21,51,.22)}
@media (prefers-color-scheme:dark){:root{--bg1:#0a0f22;--bg2:#060915;--card:#11182f;--ink:#eef1fb;--muted:#9aa6c7;--pri:#a9bbff;--pri2:#7f9bff;--line:rgba(255,255,255,.1);--tint:rgba(127,155,255,.1);--tint2:rgba(127,155,255,.2);--sh:0 24px 48px -18px rgba(0,0,0,.7)}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:"Outfit","Noto Sans Hebrew",system-ui,sans-serif;color:var(--ink);line-height:1.6;background:linear-gradient(180deg,var(--bg1),var(--bg2) 460px) fixed;-webkit-font-smoothing:antialiased}
a{color:var(--pri)}
.bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:10px;padding:10px 16px;background:color-mix(in srgb,var(--bg1) 82%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
.brand{flex:1;font-weight:800;font-size:17px;text-decoration:none;color:var(--ink)}
.bar button{width:42px;height:42px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--ink);font:inherit;font-weight:700;font-size:17px;cursor:pointer}
main{max-width:780px;margin:0 auto;padding:14px 16px 40px}
.crumbs{font-size:14px;color:var(--muted);margin:6px 0 10px}.crumbs a{color:var(--muted);text-decoration:none}.crumbs b{color:var(--ink)}
h1{font-size:clamp(28px,6.4vw,42px);line-height:1.15;font-weight:800;letter-spacing:-.4px;margin:4px 0 10px}
.lead{font-size:17px;color:var(--muted);margin:0 0 14px}
.cta{display:flex;align-items:center;justify-content:center;gap:10px;min-height:56px;padding:12px 20px;margin:14px 0;border-radius:999px;font-size:18px;font-weight:700;text-decoration:none;color:#fff;background:linear-gradient(135deg,#1e3a9e,#4f6ef7);box-shadow:0 14px 28px -12px rgba(53,88,224,.6)}
.prayer{font-family:"Taamey Frank","Times New Roman",serif;font-size:var(--fs);line-height:1.95;background:var(--card);border:1px solid var(--line);border-radius:26px;padding:20px 16px 24px;box-shadow:var(--sh);overflow-wrap:anywhere}
.prayer h3{display:table;margin:24px auto 12px;padding:5px 18px;border-radius:999px;font-family:"Outfit","Noto Sans Hebrew",sans-serif;font-size:calc(var(--fs)*.62);font-weight:700;color:var(--pri);background:var(--tint);border:1px solid var(--tint2)}
.prayer h3:first-child{margin-top:2px}
.blk{margin:0 0 6px;padding:8px 10px;text-align:center;font-size:calc(var(--fs)*1.06)}
.blk.note{font-family:"Outfit","Noto Sans Hebrew",sans-serif;font-size:calc(var(--fs)*.62);line-height:1.7;color:var(--muted);background:var(--tint);border-inline-start:3px solid var(--gold);border-radius:12px;text-align:start}
.blk .b{font-weight:700}.vn{font-family:"Outfit",sans-serif;font-size:.5em;color:#b98a2e;font-weight:700;vertical-align:.3em}
h2{font-size:19px;margin:28px 0 10px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips a{padding:8px 15px;border-radius:999px;background:var(--card);border:1px solid var(--line);text-decoration:none;font-size:15.5px;font-weight:500;color:var(--ink)}
.chips a:hover{background:var(--tint2)}
.kw{font-size:15px;color:var(--muted);margin:10px 0 0}
.nav2{display:flex;justify-content:space-between;gap:10px;margin:14px 0}.nav2 a{flex:1;text-align:center;padding:12px;border-radius:16px;background:var(--card);border:1px solid var(--line);text-decoration:none;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(64px,1fr));gap:8px}.grid a{display:grid;place-items:center;height:52px;border-radius:14px;background:var(--card);border:1px solid var(--line);text-decoration:none;font-weight:600;color:var(--ink)}
.list{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}.list a{display:block;padding:14px 16px;border-radius:18px;background:var(--card);border:1px solid var(--line);text-decoration:none;color:var(--ink);font-weight:700}.list a small{display:block;font-weight:400;color:var(--muted);font-size:14px;margin-top:3px}
footer{max-width:780px;margin:0 auto;padding:18px 16px 46px;color:var(--muted);font-size:14.5px;border-top:1px solid var(--line)}footer a{color:var(--muted)}
:focus-visible{outline:3px solid var(--pri2);outline-offset:3px;border-radius:10px}
'''
JS = "(function(){var k='siddurFs',r=document.documentElement,f=parseInt(localStorage.getItem(k)||'0',10)||24;function s(){r.style.setProperty('--fs',f+'px');try{localStorage.setItem(k,f)}catch(e){}}s();document.getElementById('fp').onclick=function(){f=Math.min(48,f+2);s()};document.getElementById('fm').onclick=function(){f=Math.max(18,f-2);s()}})();"

def page(path, title, desc, h1, lead, body, crumbs, kws=None, ld_extra=None):
    url = f'{BASE}/{enc(path)}/' if path else BASE + '/'
    bl = [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': (BASE + u)} for i, (n, u) in enumerate(crumbs)]
    ld = [{'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': bl},
          {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'description': desc, 'url': url, 'inLanguage': 'he',
           'isPartOf': {'@type': 'WebSite', 'name': 'סידור חב״ד – תהלת ה׳', 'url': BASE + '/'}, 'dateModified': TODAY}]
    cr = ' <span aria-hidden="true">›</span> '.join(
        (f'<a href="{e(u)}">{e(n)}</a>' if i < len(crumbs) - 1 else f'<b>{e(n)}</b>') for i, (n, u) in enumerate(crumbs))
    return f'''<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{f'<meta name="keywords" content="{e(", ".join(kws))}">' if kws else ''}
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="article"><meta property="og:locale" content="he_IL"><meta property="og:site_name" content="סידור חב״ד – תהלת ה׳">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}/og.jpg">
<meta name="theme-color" content="#eef1fa">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'; upgrade-insecure-requests">
<link rel="preload" href="/fonts/noto-sans-hebrew.woff2" as="font" type="font/woff2" crossorigin>
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<header class="bar"><a class="brand" href="/">סידור חב״ד – תהלת ה׳</a><button id="fm" aria-label="הקטנת הטקסט">א−</button><button id="fp" aria-label="הגדלת הטקסט">א+</button></header>
<main>
<nav class="crumbs" aria-label="מיקום">{cr}</nav>
<h1>{e(h1)}</h1>
<p class="lead">{lead}</p>
{body}
</main>
<footer><a href="/">דף הבית</a> · <a href="/תפילות/">כל התפילות והברכות</a> · <a href="/תהילים/">ספר תהילים</a><br>סידור תהלת ה׳ בנוסח חב״ד – מנוקד, עם הקראה בקול ונגישות מלאה. חינם.</footer>
<script>{JS}</script>
</body>
</html>
'''

def clean(h):
    h = re.sub(r'<p class="blk note[^"]*"[^>]*>(?:(?!</p>).)*יתווסף(?:(?!</p>).)*</p>', '', h, flags=re.S)
    h = re.sub(r'\s(?:tabindex|data-say|style|id)="[^"]*"', '', h)
    h = re.sub(r'class="blk([^"]*)"', lambda m: 'class="blk' + re.sub(r'\s(?:rv|in|cur)\b', '', m.group(1)) + '"', h)
    return h

def write(path, content):
    d = os.path.join(ROOT, path); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf8').write(content)

async def grab(pg, hid):
    await pg.evaluate("h=>{ const p=document.querySelector('.prayer'); if(p) p.remove(); location.hash=h; }", hid)
    await pg.wait_for_selector('.prayer', timeout=15000)
    await pg.wait_for_timeout(120)
    return await pg.evaluate("""()=>{ const p=document.querySelector('.prayer'); const segs=[]; let cur=null;
      for(const el of p.children){ if(el.tagName==='H3' && !el.getAttribute('style')){ cur={t:el.textContent.trim(),h:''}; segs.push(cur); } else if(cur){ cur.h+=el.outerHTML; } }
      return {html:p.innerHTML, segs, first:(p.querySelector('.blk:not(.note)')||{}).textContent||''}; }""")

async def main():
    urls = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        pg = await b.new_page(); await pg.goto('http://localhost:8765/'); await pg.wait_for_timeout(1500)
        groups = await pg.evaluate("()=>SIDDUR.map(g=>({g:g.group,items:g.items.map(i=>({id:i.id,title:i.title,sub:i.sub||''}))}))")
        hebn = await pg.evaluate("()=>Array.from({length:150},(_,i)=>heb(i+1))")
        slug_of, name_of, group_of = {}, {}, {}
        for g in groups:
            for it in g['items']:
                assert it['id'] in ITEMS, it['id']
                slug_of[it['id']] = ITEMS[it['id']][0]; name_of[ITEMS[it['id']][0]] = it['title']; group_of[it['id']] = g
        for (iid, pt), v in PARTS.items(): name_of[v[0]] = v[1]
        skipped = []
        cta = lambda hid, t='🔊 להקראה בקול – פתיחה בסידור המלא': f'<a class="cta" href="/#{hid}">{t}</a>'
        def rel(group_items, me):
            ch = [f'<a href="/{s}/">{e(name_of[s])}</a>' for s in group_items if s != me and s not in skipslugs]
            pop = [f'<a href="/{s}/">{e(name_of[s])}</a>' for s in POPULAR if s != me and s not in group_items]
            return ('<section><h2>עוד באותו נושא</h2><div class="chips">' + ''.join(ch) + '</div></section>' if ch else '') + \
                   '<section><h2>תפילות וברכות מבוקשות</h2><div class="chips">' + ''.join(pop) + '<a href="/תהילים/">ספר תהילים</a></div></section>'
        kwline = lambda k: '<p class="kw">נושאים בדף: ' + ' · '.join(e(x) for x in k) + '</p>'
        # ---- pre-pass: render every item, skip the ones that are still placeholders
        grabbed = {}
        for g in groups:
            for it in g['items']:
                r = await grab(pg, it['id']); grabbed[it['id']] = r
                txt = re.sub(r'<p class="blk note.*?</p>', '', clean(r['html']), flags=re.S)
                n = len(re.sub(r'<[^>]+>', '', txt).strip()); ph = 'יתווסף' in r['html']
                print(it['id'], n, 'placeholder' if ph else '')
                if n < 60 or (ph and n < 150):
                    skipped.append(it['id']); shutil.rmtree(os.path.join(ROOT, slug_of[it['id']]), ignore_errors=True)
        skipslugs = {slug_of[i] for i in skipped}
        # ---- items
        for g in groups:
            gslugs = [slug_of[i['id']] for i in g['items']]
            for it in g['items']:
                slug, h1, title, desc, kws = ITEMS[it['id']]
                if it['id'] in skipped: continue
                r = grabbed[it['id']]
                lead = e(desc)
                body = cta(it['id']) + f'<article class="prayer">{clean(r["html"])}</article>' + kwline(kws) + cta(it['id']) + rel(gslugs, slug)
                write(slug, page(slug, title, desc, h1, lead, body, [('סידור חב״ד', '/'), (g['g'], '/תפילות/'), (it['title'], f'/{enc(slug)}/')], kws)); urls.append(slug)
                sib = [v[0] for (iid, pt), v in PARTS.items() if iid == it['id']]
                for sg in r['segs']:
                    key = (it['id'], sg['t'])
                    if key not in PARTS: continue
                    ps, ph1, ptitle, pdesc, pk = PARTS[key]
                    body = cta(it['id']) + f'<article class="prayer">{clean(sg["h"])}</article>' + kwline(pk) + \
                        f'<p class="kw">חלק מתוך <a href="/{slug}/">{e(it["title"])}</a>.</p>' + cta(it['id']) + rel(sib, ps)
                    write(ps, page(ps, ptitle, pdesc, ph1, e(pdesc), body, [('סידור חב״ד', '/'), (it['title'], f'/{enc(slug)}/'), (ph1, f'/{enc(ps)}/')], pk)); urls.append(ps)
                missing = [k for k in PARTS if k[0] == it['id'] and k[1] not in [s['t'] for s in r['segs']]]
                assert not missing, missing
        # ---- hub of prayers
        hub = ''
        for g in groups:
            hub += f'<h2>{e(g["g"])}</h2><div class="list">' + ''.join(
                f'<a href="/{slug_of[i["id"]]}/">{e(i["title"])}<small>{e(i["sub"])}</small></a>' for i in g['items'] if i['id'] not in skipped) + '</div>'
        hub += '<h2>ברכות ותפילות קצרות</h2><div class="chips">' + ''.join(f'<a href="/{v[0]}/">{e(v[1])}</a>' for v in PARTS.values()) + '</div>'
        hub += '<h2>תהילים</h2><div class="chips"><a href="/תהילים/">כל 150 פרקי התהילים</a></div>'
        hd = 'כל התפילות והברכות בסידור תהלת ה׳ בנוסח חב״ד, מנוקדות ועם הקראה בקול: שחרית, מנחה, ערבית, ברכת המזון, קריאת שמע, ברכות, שבת, חגים ותהילים.'
        write('תפילות', page('תפילות', 'כל התפילות והברכות – סידור חב״ד מנוקד עם הקראה', hd, 'כל התפילות והברכות', e(hd), hub, [('סידור חב״ד', '/'), ('כל התפילות', '/' + enc('תפילות') + '/')])); urls.append('תפילות')
        # ---- tehillim
        await pg.evaluate("()=>loadTehillim()")
        for n in range(1, 151):
            r = await grab(pg, f'teh-{n}')
            hn = hebn[n - 1]
            first = ' '.join(plain(r['first']).split()[1:5]).strip(' ׃:,.') if r['first'] else ''
            first = re.sub(r'^\S*\d\S*\s*', '', first)
            title = f'תהילים פרק {hn} מנוקד (פרק {n})' + (f' – {first}' if first else '')
            desc = f'תהילים פרק {hn} (פרק {n}) עם ניקוד מלא' + (f': „{first}…”' if first else '') + '. לקריאה נוחה בטלפון ועם הקראה בקול, חינם – מתוך סידור חב״ד.'
            kws = [f'תהילים פרק {hn}', f'תהילים {n}', f'תהילים פרק {n}', f'תהילים פרק {hn} מנוקד', f'פרק {hn} בתהילים']
            nav = '<div class="nav2">' + (f'<a href="/תהילים/{n+1}/">פרק {hebn[n]} ›</a>' if n < 150 else '') + '<a href="/תהילים/">כל הפרקים</a>' + (f'<a href="/תהילים/{n-1}/">‹ פרק {hebn[n-2]}</a>' if n > 1 else '') + '</div>'
            body = cta(f'teh-{n}') + f'<article class="prayer">{clean(r["html"])}</article>' + nav + kwline(kws[:3]) + \
                '<section><h2>תפילות וברכות מבוקשות</h2><div class="chips">' + ''.join(f'<a href="/{s}/">{e(name_of[s])}</a>' for s in POPULAR[:6]) + '</div></section>'
            path = f'תהילים/{n}'
            write(path, page(path, title, desc, f'תהילים פרק {hn}', e(desc), body, [('סידור חב״ד', '/'), ('תהילים', '/' + enc('תהילים') + '/'), (f'פרק {hn}', f'/{enc(path)}/')], kws)); urls.append(path)
        td = 'ספר תהילים המלא – כל 150 הפרקים עם ניקוד מלא, לקריאה נוחה בטלפון ועם הקראה בקול. בחרו פרק.'
        tb = '<div class="grid">' + ''.join(f'<a href="/תהילים/{n}/" aria-label="תהילים פרק {hebn[n-1]}">{hebn[n-1]}</a>' for n in range(1, 151)) + '</div>' + \
             cta('teh', 'תהילים יומי, תהילים אישי ופסוקים לפי השם – בסידור המלא')
        write('תהילים', page('תהילים', 'ספר תהילים מנוקד – כל 150 הפרקים עם הקראה | סידור חב״ד', td, 'ספר תהילים – כל הפרקים', e(td), tb, [('סידור חב״ד', '/'), ('תהילים', '/' + enc('תהילים') + '/')], ['תהילים', 'ספר תהילים', 'תהילים מנוקד', 'תהילים לקריאה'])); urls.append('תהילים')
        await b.close()
    # ---- sitemap
    sm = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf8').read()
    sm = re.sub(r'\s*<!-- seo-pages -->.*?<!-- /seo-pages -->', '', sm, flags=re.S)
    block = '\n  <!-- seo-pages -->' + ''.join(
        f'\n  <url><loc>{BASE}/{enc(u)}/</loc><lastmod>{TODAY}</lastmod><changefreq>monthly</changefreq><priority>{"0.9" if "/" not in u else "0.6"}</priority></url>' for u in urls) + '\n  <!-- /seo-pages -->'
    sm = sm.replace('</urlset>', block + '\n</urlset>')
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf8').write(sm)
    json.dump({'pages': urls, 'names': name_of}, open(os.path.join(ROOT, 'tools', 'seo_pages.json'), 'w', encoding='utf8'), ensure_ascii=False)
    print('pages', len(urls), 'skipped', skipped)

asyncio.run(main())
