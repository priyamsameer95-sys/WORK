//! Local single-threaded search core. One instance per Web Worker.
//! The build produces normalized tab-separated input. No network imports.
use std::{cell::RefCell, collections::HashMap};
#[derive(Default)]
struct Engine {
    words: HashMap<String, Vec<u32>>,
    lex: Vec<String>,
    ids: HashMap<u64, u32>,
    meta: Vec<(i16, bool)>,
    names: Vec<String>,
    records: bool,
}
fn slug(s: &str) -> String {
    s.chars().filter(|c| c.is_alphanumeric()).collect()
}
fn fingerprint(s: &str) -> u64 {
    s.bytes().fold(14695981039346656037u64, |h, b| {
        (h ^ b as u64).wrapping_mul(1099511628211)
    })
}
fn stem(t: &str) -> &str {
    if t.len() > 3
        && t.ends_with('s')
        && !["ss", "us", "is", "ies", "ics", "news", "nss"]
            .iter()
            .any(|x| t.ends_with(x))
    {
        &t[..t.len() - 1]
    } else {
        t
    }
}
const SKIP:&str=" a an any about all api apis and are at as available building by can data dataset datasets do does find for from get give how i in information is it list me my need of on or please public search show some the this to using what where which with want you use देखना देखो का की के में हैं बताओ ";
fn omit(w: &str) -> bool {
    w.is_empty() || SKIP.split_whitespace().any(|x| x == w)
}
// Optimal string alignment distance bounded by two edits.
fn distance(a: &str, b: &str, bound: usize) -> usize {
    let (a, b) = (a.as_bytes(), b.as_bytes());
    if a.len().abs_diff(b.len()) > bound || a.len() > 32 || b.len() > 32 {
        return 99;
    }
    let mut r = [[0usize; 33]; 3];
    for j in 0..=b.len() {
        r[0][j] = j
    }
    for i in 1..=a.len() {
        let (p, c, old) = ((i - 1) % 3, i % 3, (i + 1) % 3);
        r[c][0] = i;
        let mut min = i;
        for j in 1..=b.len() {
            let mut v = (r[p][j] + 1)
                .min(r[c][j - 1] + 1)
                .min(r[p][j - 1] + usize::from(a[i - 1] != b[j - 1]));
            if i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1] {
                v = v.min(r[old][j - 2] + 1)
            }
            r[c][j] = v;
            min = min.min(v)
        }
        if min > bound {
            return 99;
        }
    }
    r[a.len() % 3][b.len()]
}
fn synonyms(w: &str) -> &'static str {
    match w {
        "water" | "पानी" | "जल" | "pani" | "eau" => {
            "water groundwater hydrology aquifer जल पानी"
        }
        "groundwater" | "aquifer" | "भूजल" | "nappes" => {
            "groundwater aquifer piezometric piezometer piezometre piezometrie भूजल"
        }
        "level" | "depth" | "स्तर" | "गहराई" => {
            "level depth piezometric hauteur niveau niveaux स्तर"
        }
        "quality" | "qualite" | "गुणवत्ता" => {
            "quality qualite chemistry chemical contamination pollutant analyses nitrate गुणवत्ता"
        }
        "india" | "indian" | "भारत" | "bharat" => "india indian bharat भारत",
        "government" | "govt" | "gov" | "सरकारी" => {
            "government govt gov ministry national official सरकारी"
        }
        "river" | "नदी" => "river stream watercourse नदी",
        "rain" | "rainfall" | "barish" | "बारिश" | "वर्षा" => {
            "rain rainfall precipitation monsoon बारिश वर्षा"
        }
        "weather" | "mausam" | "मौसम" => "weather meteorological meteo forecast मौसम",
        "aqi" => "aqi airquality pm25",
        "pollution" | "प्रदूषण" => "pollution pollutant contamination प्रदूषण",
        "air" | "वायु" => "air airquality वायु",
        "mandi" | "मंडी" => "mandi agricultural commodity मंडी",
        "price" | "bhav" | "भाव" => "price cost bhav मूल्य भाव",
        "stock" | "equity" => "stock market equity",
        "population" | "जनसंख्या" => "population demographic census जनसंख्या",
        "environment" => "environment ecology environmental",
        "irrigation" => "irrigation irrigated",
        "maharastra" => "maharashtra",
        "ondc" => "ondc",
        "school" | "education" | "शिक्षा" => "school education educational शिक्षा",
        "hospital" | "health" | "स्वास्थ्य" => {
            "hospital health medical healthcare स्वास्थ्य"
        }
        "transport" | "transit" | "transportation" => "transport transit transportation",
        "rail" | "train" | "railway" => "train railway rail",
        "maps" | "map" | "mapping" => "map maps geocoding geographic",
        "postcode" | "pincode" | "zipcode" | "postal" => "postcode pincode zipcode postal",
        "food" | "recipe" => "food recipe meal",
        "currency" | "forex" => "currency forex fx",
        "book" | "reading" => "book library reading",
        "test" | "mock" | "dummy" => "test mock placeholder sample dummy",
        "social" | "welfare" => "social welfare humanitarian",
        "usa" | "america" => "usa unitedstates american",
        "uk" | "britain" => "uk british unitedkingdom england",
        "bengaluru" | "bangalore" => "bangalore bengaluru",
        "punjab" | "पंजाब" => "punjab पंजाब",
        "rajasthan" | "राजस्थान" => "rajasthan राजस्थान",
        "bihar" | "बिहार" => "bihar बिहार",
        "assam" | "असम" => "assam असम",
        "delhi" | "दिल्ली" => "delhi दिल्ली",
        _ => "",
    }
}
impl Engine {
    fn load(text: &str, records: bool) -> Self {
        let mut s = Self {
            records,
            ..Self::default()
        };
        for (i, line) in text.lines().enumerate() {
            let mut cols = line.split('\t');
            let rank = cols.next().unwrap_or("0").parse().unwrap_or_default();
            let open = cols.next() == Some("1");
            let id = cols.next().unwrap_or("");
            let title = cols.next().unwrap_or("");
            s.meta.push((rank, open));
            if !id.is_empty() {
                s.ids.insert(fingerprint(&slug(id)), i as u32);
            }
            if !records {
                s.names.push(slug(title))
            }
            // Posting = document id in the high 24 bits, match weight in the low 8.
            for (text, weight) in [
                (title, 34u32),
                (cols.next().unwrap_or(""), 24),
                (cols.next().unwrap_or(""), 13),
                (cols.next().unwrap_or(""), 7),
            ] {
                for word in text.split_ascii_whitespace() {
                    let word = stem(word);
                    if word.len() > 72 || word.is_empty() {
                        continue;
                    }
                    let v = if let Some(v) = s.words.get_mut(word) {
                        v
                    } else {
                        s.words.entry(word.to_string()).or_default()
                    };
                    if v.last().is_none_or(|prev| prev >> 8 != i as u32) {
                        v.push((i as u32) << 8 | weight)
                    }
                }
            }
        }
        s.lex = s.words.keys().cloned().collect();
        s.lex.sort_unstable();
        s
    }
    fn variants<'a>(&'a self, w: &'a str, prefix: bool, literal: bool) -> Vec<(&'a str, i32)> {
        let mut v = vec![(w, 100)];
        if literal {
            return v;
        }
        for synonym in synonyms(w).split_whitespace() {
            if synonym != w {
                v.push((synonym, 75))
            }
        }
        let has = self.words.contains_key(w);
        if prefix && w.len() >= 2 && !w.chars().any(|x| x.is_numeric()) && (!has || w.len() > 2) {
            let start = self.lex.partition_point(|k| k.as_str() < w);
            for k in self.lex[start..]
                .iter()
                .take(96)
                .take_while(|k| k.starts_with(w))
            {
                if k != w {
                    v.push((k.as_str(), if has { 47 } else { 78 }))
                }
            }
        }
        if !self.records
            && !has
            && v.len() == 1
            && (4..=24).contains(&w.len())
            && w.bytes().all(|x| x.is_ascii_alphabetic())
        {
            let mut cand = vec![];
            let max = if w.len() >= 7 { 2 } else { 1 };
            for k in &self.lex {
                if k.len() < 4 || k.len().abs_diff(w.len()) > max || !k.is_ascii() {
                    continue;
                }
                let d = distance(&w, k, max);
                if d <= max {
                    cand.push((
                        d,
                        k.as_bytes()[0] != w.as_bytes()[0],
                        std::cmp::Reverse(self.words[k].len()),
                        k,
                    ))
                }
            }
            cand.sort_unstable();
            if let Some(best) = cand.first() {
                for x in cand.iter().take(2).filter(|x| x.0 == best.0) {
                    v.push((x.3, if x.0 == 1 { 68 } else { 53 }));
                }
            }
        }
        v
    }
    fn search(&self, q: &str, flags: u32) -> Vec<u32> {
        let (no_key, typing, literal) = (flags & 1 > 0, flags & 2 > 0, flags & 4 > 0);
        let direct = slug(q);
        if let Some(&id) = self.ids.get(&fingerprint(&direct)) {
            if !no_key || self.meta[id as usize].1 {
                return vec![id];
            }
        }
        // Support direct non-browser callers and the same compound terms as the UI.
        let phrased = q
            .replace("ground water", "groundwater")
            .replace("water table", "groundwater level");
        let mut tokens: Vec<&str> = vec![];
        for w in phrased
            .split_whitespace()
            .filter(|w| !omit(w))
            .map(stem)
            .take(20)
        {
            if !tokens.contains(&w) {
                tokens.push(w)
            }
        }
        if typing && tokens.is_empty() {
            return vec![];
        }
        let n = self.meta.len();
        let mut totals = vec![0i32; n];
        let mut counts = vec![0u8; n];
        let mut marks = vec![0i32; n];
        let mut touched = Vec::new();
        for (pos, w) in tokens.iter().enumerate() {
            let prefix = pos == tokens.len() - 1
                && (typing || (!self.records && !self.words.contains_key(*w) && w.len() >= 5));
            let choices = self.variants(w, prefix, literal);
            for (word, confidence) in choices {
                if let Some(postings) = self.words.get(word) {
                    for p in postings {
                        let i = (p >> 8) as usize;
                        if counts[i] as usize != pos {
                            continue;
                        }
                        if marks[i] == 0 {
                            touched.push(i)
                        }
                        marks[i] = marks[i].max((p & 255) as i32 * confidence)
                    }
                }
            }
            for i in touched.drain(..) {
                counts[i] += 1;
                totals[i] += marks[i];
                marks[i] = 0
            }
        }
        let mut hits = Vec::new();
        for i in 0..n {
            let (bonus, open) = self.meta[i];
            if no_key && !open {
                continue;
            }
            let exact = !self.records && self.names[i] == direct;
            if counts[i] as usize != tokens.len() && !exact {
                continue;
            }
            let mut score = totals[i] + bonus as i32;
            if !self.records
                && self.names[i].contains("water")
                && tokens.iter().any(|x| {
                    matches!(
                        *x,
                        "groundwater" | "water" | "quality" | "aquifer" | "भूजल" | "पानी" | "जल"
                    )
                })
            {
                score += 400
            }
            if exact {
                score += if bonus < 110 { 400 } else { 40000 }
            } else if !self.records && !direct.is_empty() && self.names[i].starts_with(&direct) {
                score += 1300
            }
            hits.push((-score, i as u32))
        }
        hits.sort_unstable();
        hits.into_iter().map(|x| x.1).collect()
    }
}
#[derive(Default)]
struct Worker {
    engine: Engine,
    input: Vec<u8>,
    results: Vec<u32>,
}
thread_local! {static WORKER: RefCell<Worker>=RefCell::new(Worker::default());}
// Interface to a single worker. JavaScript writes only to the returned input buffer.
#[no_mangle]
pub extern "C" fn prepare(len: usize) -> *mut u8 {
    WORKER.with_borrow_mut(|w| {
        w.input.resize(len, 0);
        w.input.as_mut_ptr()
    })
}
#[no_mangle]
pub extern "C" fn load(records: u32) -> usize {
    WORKER.with_borrow_mut(|w| {
        let input = std::mem::take(&mut w.input);
        w.engine = Engine::load(std::str::from_utf8(&input).unwrap_or(""), records == 1);
        w.engine.meta.len()
    })
}
#[no_mangle]
pub extern "C" fn search(flags: u32) -> usize {
    WORKER.with_borrow_mut(|w| {
        w.results = w
            .engine
            .search(std::str::from_utf8(&w.input).unwrap_or(""), flags);
        w.results.len()
    })
}
#[no_mangle]
pub extern "C" fn ids() -> *const u32 {
    WORKER.with_borrow(|w| w.results.as_ptr())
}
#[cfg(test)]
mod tests {
    use super::*;
    const ROWS:&str="20\t1\ta001\tgroundwater level\twater\tindia\t\n0\t0\ta002\twater quality\twater\tindia\t\n0\t1\ta003\tweather\tsoil\tfrance\t";
    #[test]
    fn rank_and_access() {
        let e = Engine::load(ROWS, false);
        assert_eq!(e.search("water", 0), [1, 0]);
        assert_eq!(e.search("water", 1), [0]);
        assert_eq!(e.search("quality", 1), [] as [u32; 0]);
    }
    #[test]
    fn ids_and_languages() {
        let e = Engine::load(ROWS, true);
        assert_eq!(e.search("a002", 0), [1]);
        assert_eq!(e.search("a002", 1), [] as [u32; 0]);
        assert_eq!(e.search("पानी गुणवत्ता", 0), [1]);
        assert_eq!(e.search("भूजल", 0), [0]);
        assert_eq!(e.search("water table india", 0), [0]);
        assert_eq!(e.search("ground water levels", 0), [0]);
    }
    #[test]
    fn spelling() {
        let e = Engine::load(ROWS, false);
        assert_eq!(e.search("watre", 0), [1, 0]);
        assert_eq!(e.search("wethaer", 0), [2]);
        assert_eq!(e.search("watre", 4), [] as [u32; 0]);
        assert_eq!(e.search("qua", 2), [1]);
    }
}
