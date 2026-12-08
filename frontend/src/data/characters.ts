import type { ExpressionProfile } from "../vendor/talking-avatar/renderer.ts";
import type { Lang } from "../types.ts";

export type CharacterId = "egyptian_craftsman" | "egyptian_craftswoman" | "egyptian_historian";
export type Gender = "female" | "male";

/** What the model of a character IS. Only "original" may be presented as the character's real design. */
export type ModelStatus = "original" | "standin";

export interface CharacterConfig {
  id: CharacterId;
  name: Record<Lang, string>;
  /** Short role line shown under the name on the selector cards (display only; the internal id never changes). */
  title: Record<Lang, string>;
  gender: Gender;
  ageRange: [number, number];
  description: Record<Lang, string>;
  specialty: Record<Lang, string>;
  personality: Record<Lang, string>;
  /** Final character model (GLB 2.0, see public/avatars/characters/MODEL_SPEC.md). Loaded automatically as soon as the file exists. */
  model: string;
  thumbnail: string;
  /** Derived stand-in (tools/build_standins): Rocketbox base with galabeya/dress, headwear and (historian) book, shown with a visible warning ONLY while `model`
   * has not been delivered. The face is the generic Rocketbox face: never an authentic character design. */
  standIn: string;
  /** Names of the server-side voice profiles (tts-service/voice_profiles.py, environment variables). The frontend never holds voice ids or keys. */
  voiceProfiles: Record<Lang, string>;
  languages: Lang[];
  expression: ExpressionProfile;
  animation: { head: "calm" | "gentle" | "lively"; gestures: string[]; props: string[] };
}

const BASE = (import.meta.env?.BASE_URL as string | undefined) ?? "/";
const dir = (id: CharacterId) => `${BASE}avatars/characters/${id}`;

export const CHARACTER_LIST: CharacterConfig[] = [
  {
    id: "egyptian_craftsman",
    name: { ar: "عم عبد الرحمن", en: "Uncle Abdelrahman" },
    title: { ar: "الحرفي المصري الأصيل", en: "The Traditional Egyptian Craftsman" },
    gender: "male", ageRange: [65, 75],
    description: { ar: "حرفي مصري مسنّ بجلباب بلدي وطاقية قطنية تقليدية، ودود وحكيم، قضى عقودًا في الحرف اليدوية ويشرح الأدوات والخامات والخطوات.", en: "An elderly Egyptian craftsman in a plain cotton galabeya and a fitted taqiyah, friendly and wise, with decades of experience; he explains tools, materials and steps." },
    specialty: { ar: "النجارة وأشغال المعادن والأدوات والخامات", en: "Woodworking, metalwork, tools and materials" },
    personality: { ar: "ودود · حكيم · صبور · خبير", en: "Friendly · wise · patient · experienced" },
    model: `${dir("egyptian_craftsman")}/model.glb`, thumbnail: `${dir("egyptian_craftsman")}/thumbnail.png`, standIn: `${dir("egyptian_craftsman")}/assets/standin.glb`,
    voiceProfiles: { ar: "CRAFTSMAN_AR", en: "CRAFTSMAN_EN" }, languages: ["ar", "en"],
    expression: { blinkScale: 1.15, brow: { speaking: 0.02, listening: 0.07, thinking: 0.18 }, smile: { speaking: 0.06, listening: 0.14, thinking: 0.03 }, headSway: 0.028, headNod: 0.02 },
    animation: { head: "gentle", gestures: ["explain", "demonstrate"], props: [] },
  },
  {
    id: "egyptian_craftswoman",
    name: { ar: "الحاجة فاطمة", en: "Hajja Fatma" },
    title: { ar: "الحرفية المصرية", en: "The Egyptian Craftswoman" },
    gender: "female", ageRange: [45, 65],
    description: { ar: "حرفية مصرية من الريف، دافئة وخبيرة، بطرحة قطنية وجلباب بلدي مطرّز، تشرح التطريز والأقمشة والأعمال اليدوية خطوة بخطوة.", en: "A warm, experienced village craftswoman in a cotton headscarf and an embroidered country dress, who explains embroidery, textiles and handmade crafts step by step." },
    specialty: { ar: "التطريز والمنسوجات والحرف اليدوية المنزلية", en: "Embroidery, textiles and household handicrafts" },
    personality: { ar: "حنون · دافئة · صبورة · عملية", en: "Caring · warm · patient · practical" },
    model: `${dir("egyptian_craftswoman")}/model.glb`, thumbnail: `${dir("egyptian_craftswoman")}/thumbnail.png`, standIn: `${dir("egyptian_craftswoman")}/assets/standin.glb`,
    voiceProfiles: { ar: "CRAFTSWOMAN_AR", en: "CRAFTSWOMAN_EN" }, languages: ["ar", "en"],
    expression: { blinkScale: 1, brow: { speaking: 0.03, listening: 0.06, thinking: 0.16 }, smile: { speaking: 0.1, listening: 0.24, thinking: 0.05 }, headSway: 0.032, headNod: 0.018 },
    animation: { head: "lively", gestures: ["demonstrate", "smile", "explain"], props: [] },
  },
  {
    id: "egyptian_historian",
    name: { ar: "يوسف", en: "Youssef" },
    title: { ar: "الباحث الجامعي في التراث المصري", en: "Egyptian Heritage Researcher" },
    gender: "male", ageRange: [23, 30],
    description: { ar: "طالب جامعي باحث في التراث المصري، متعلّم وواثق وودود، يمسك كتابًا مفتوحًا ويقدّم السياق التاريخي الموثق.", en: "An educated young Egyptian university student researching heritage, confident and approachable, holding an open book and giving documented historical context." },
    specialty: { ar: "التاريخ المصري والتراث والعادات والتقاليد والحرف", en: "Egyptian history, heritage, customs and crafts" },
    personality: { ar: "ذكي · واثق · متحمس · مهذّب", en: "Intelligent · confident · enthusiastic · courteous" },
    model: `${dir("egyptian_historian")}/model.glb`, thumbnail: `${dir("egyptian_historian")}/thumbnail.png`, standIn: `${dir("egyptian_historian")}/assets/standin.glb`,
    voiceProfiles: { ar: "HISTORIAN_AR", en: "HISTORIAN_EN" }, languages: ["ar", "en"],
    expression: { blinkScale: 1.05, brow: { speaking: 0.05, listening: 0.06, thinking: 0.2 }, smile: { speaking: 0.05, listening: 0.1, thinking: 0.02 }, headSway: 0.016, headNod: 0.022, gaze: { headPitch: 0.4, eyeDown: 1.0, userMs: [3200, 6200], bookMs: [1400, 2600], thinkingBook: true } },
    animation: { head: "gentle", gestures: ["hold_open_book", "read", "nod", "explain"], props: ["open_book"] },
  },
];

export class RegistryError extends Error {}

const ID_RE = /^[a-z][a-z0-9_]*$/;

/** Rejects duplicate ids, missing fields and unsafe/invalid model paths. Run at module load: a broken registry fails loudly, not at click time. */
export function validateRegistry(list: CharacterConfig[]): CharacterConfig[] {
  const seen = new Set<string>();
  const text = (o: unknown, where: string) => {
    const r = o as Record<string, unknown> | undefined;
    for (const l of ["ar", "en"]) if (typeof r?.[l] !== "string" || !(r[l] as string).trim()) throw new RegistryError(`${where}.${l} is missing`);
  };
  for (const c of list) {
    if (!ID_RE.test(c.id ?? "")) throw new RegistryError(`invalid id: ${String(c.id)}`);
    if (seen.has(c.id)) throw new RegistryError(`duplicate character id: ${c.id}`);
    seen.add(c.id);
    for (const f of ["name", "title", "description", "specialty", "personality", "voiceProfiles"] as const) text(c[f], `${c.id}.${f}`);
    if (c.gender !== "female" && c.gender !== "male") throw new RegistryError(`${c.id}: gender must be female|male`);
    if (!Array.isArray(c.ageRange) || c.ageRange.length !== 2 || !(c.ageRange[0] > 0 && c.ageRange[1] >= c.ageRange[0])) throw new RegistryError(`${c.id}: invalid ageRange`);
    for (const f of ["model", "standIn"] as const) {
      const v = c[f];
      if (typeof v !== "string" || !/\.glb$/i.test(v) || v.includes("..") || /^[a-z]+:\/\//i.test(v) || v.startsWith("//")) throw new RegistryError(`${c.id}: invalid ${f} path "${String(v)}"`);
    }
    if (typeof c.thumbnail !== "string" || !c.thumbnail || c.thumbnail.includes("..")) throw new RegistryError(`${c.id}: invalid thumbnail path`);
    if (!c.languages?.length || c.languages.some((l) => l !== "ar" && l !== "en")) throw new RegistryError(`${c.id}: languages must list ar and/or en`);
    if (!c.expression || !c.animation) throw new RegistryError(`${c.id}: expression/animation profile missing`);
  }
  const models = list.map((c) => c.model);
  if (new Set(models).size !== models.length) throw new RegistryError("two characters share one model path");
  const profiles = list.flatMap((c) => [c.voiceProfiles.ar, c.voiceProfiles.en]);
  if (new Set(profiles).size !== profiles.length) throw new RegistryError("two voice profiles share one name");
  return list;
}

export const CHARACTERS: CharacterConfig[] = validateRegistry(CHARACTER_LIST);
export const DEFAULT_CHARACTER: CharacterId = CHARACTERS[0].id;
export const getCharacter = (id: string): CharacterConfig => CHARACTERS.find((c) => c.id === id) ?? CHARACTERS[0];
export const isCharacterId = (id: unknown): id is CharacterId => CHARACTERS.some((c) => c.id === id);

/** True only when the bytes at `url` start with the GLB magic. A dev server answering a missing file with index.html (HTTP 200) is NOT a model. */
export async function probeGlb(url: string, fetcher: typeof fetch = fetch, signal?: AbortSignal): Promise<boolean> {
  try {
    const res = await fetcher(url, { headers: { Range: "bytes=0-3" }, signal });
    if (!res.ok) return false;
    const buf = new Uint8Array(await res.arrayBuffer());
    return buf.length >= 4 && buf[0] === 0x67 && buf[1] === 0x6c && buf[2] === 0x54 && buf[3] === 0x46;   // "glTF"
  } catch { return false; }
}

export interface ResolvedModel { url: string; status: ModelStatus }

/** The delivered model if it exists, otherwise the generic stand-in. Called on every selection, so delivering a GLB needs no code change. */
export async function resolveModel(c: CharacterConfig, probe: (u: string) => Promise<boolean> = probeGlb): Promise<ResolvedModel> {
  return (await probe(c.model)) ? { url: c.model, status: "original" } : { url: c.standIn, status: "standin" };
}
