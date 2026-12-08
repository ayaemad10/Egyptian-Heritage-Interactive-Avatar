import assert from "node:assert/strict";
import { test } from "node:test";
import { CHARACTERS, CHARACTER_LIST, RegistryError, getCharacter, probeGlb, resolveModel, validateRegistry } from "./characters.ts";

const clone = () => structuredClone(CHARACTER_LIST);
const GLB = new Uint8Array([0x67, 0x6c, 0x54, 0x46, 2, 0, 0, 0]);
const res = (body: Uint8Array | string, ok = true) => ({ ok, arrayBuffer: async () => (typeof body === "string" ? new TextEncoder().encode(body) : body).buffer }) as unknown as Response;

test("exactly three active characters with the required ids, names and genders", () => {
  assert.deepEqual(CHARACTERS.map((c) => c.id), ["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"]);
  assert.deepEqual(CHARACTERS.map((c) => c.name.ar), ["عم عبد الرحمن", "الحاجة فاطمة", "يوسف"]);
  assert.deepEqual(CHARACTERS.map((c) => c.name.en), ["Uncle Abdelrahman", "Hajja Fatma", "Youssef"]);
  assert.deepEqual(CHARACTERS.map((c) => c.gender), ["male", "female", "male"]);   // the historian is MALE
});

test("subtitles follow the brief and ids are unchanged", () => {
  assert.deepEqual(CHARACTERS.map((c) => c.title.ar), ["الحرفي المصري الأصيل", "الحرفية المصرية", "الباحث الجامعي في التراث المصري"]);
  assert.deepEqual(CHARACTERS.map((c) => c.title.en), ["The Traditional Egyptian Craftsman", "The Egyptian Craftswoman", "Egyptian Heritage Researcher"]);
  assert.deepEqual(CHARACTERS.map((c) => c.voiceProfiles.ar), ["CRAFTSMAN_AR", "CRAFTSWOMAN_AR", "HISTORIAN_AR"]);   // display names never touch voice mapping
});

test("the Pharaoh and the Queen are not in the active registry", () => {
  for (const id of ["king", "queen", "pharaoh"]) assert.equal(CHARACTERS.some((c) => c.id === id || c.model.includes(`/${id}.`) || c.standIn.includes(`/${id}.`)), false);
  assert.ok(CHARACTERS.every((c) => !/legacy-royal|queen|king/.test(c.model + c.standIn)));
  assert.equal(new Set(CHARACTERS.map((c) => c.standIn)).size, 3);              // even the placeholders are three different models
});

test("each character has its own model path, thumbnail, voice profiles, expression and animation profile", () => {
  assert.equal(new Set(CHARACTERS.map((c) => c.model)).size, 3);
  assert.equal(new Set(CHARACTERS.map((c) => c.thumbnail)).size, 3);
  assert.equal(new Set(CHARACTERS.flatMap((c) => [c.voiceProfiles.ar, c.voiceProfiles.en])).size, 6);
  assert.equal(new Set(CHARACTERS.map((c) => JSON.stringify(c.expression))).size, 3);
  assert.deepEqual(CHARACTERS.map((c) => c.voiceProfiles.ar), ["CRAFTSMAN_AR", "CRAFTSWOMAN_AR", "HISTORIAN_AR"]);
  assert.ok(CHARACTERS.every((c) => c.languages.includes("ar") && c.languages.includes("en")));
});

test("the researcher (id egyptian_historian) is configured with an OPEN book as an essential prop and a book-holding pose", () => {
  const h = getCharacter("egyptian_historian");
  assert.ok(h.animation.props.includes("open_book")); assert.ok(h.animation.gestures.includes("hold_open_book"));
  assert.ok(!getCharacter("egyptian_craftsman").animation.props.length);
});

test("ages and specialties match the brief", () => {
  assert.deepEqual(getCharacter("egyptian_craftsman").ageRange, [65, 75]);
  assert.deepEqual(getCharacter("egyptian_craftswoman").ageRange, [45, 65]);
  assert.deepEqual(getCharacter("egyptian_historian").ageRange, [23, 30]);
  assert.match(getCharacter("egyptian_craftsman").specialty.en, /Woodworking/);
  assert.match(getCharacter("egyptian_craftswoman").specialty.en, /Embroidery/);
  assert.match(getCharacter("egyptian_historian").specialty.en, /history/i);
});

test("registry validation rejects duplicate ids, missing fields, bad paths and shared models", () => {
  const dup = clone(); dup[1].id = dup[0].id; assert.throws(() => validateRegistry(dup), /duplicate/);
  const noName = clone(); (noName[0].name as { en: string }).en = ""; assert.throws(() => validateRegistry(noName), RegistryError);
  const badGender = clone(); (badGender[0] as { gender: string }).gender = "x"; assert.throws(() => validateRegistry(badGender), /gender/);
  for (const bad of ["../secret.glb", "https://evil.example/m.glb", "//evil/m.glb", "avatars/m.png"]) {
    const l = clone(); l[0].model = bad; assert.throws(() => validateRegistry(l), /model path/, bad);
  }
  const shared = clone(); shared[1].model = shared[0].model; assert.throws(() => validateRegistry(shared), /share one model/);
  const sharedVoice = clone(); sharedVoice[1].voiceProfiles.ar = sharedVoice[0].voiceProfiles.ar; assert.throws(() => validateRegistry(sharedVoice), /voice profiles/);
  const badLang = clone(); (badLang[0].languages as string[]) = ["fr"]; assert.throws(() => validateRegistry(badLang), /languages/);
  const noProfile = clone(); delete (noProfile[0] as Partial<typeof noProfile[0]>).expression; assert.throws(() => validateRegistry(noProfile), /expression/);
});

test("probeGlb: real GLB yes; index.html with HTTP 200 (SPA fallback), 404 and network errors no", async () => {
  assert.equal(await probeGlb("/m.glb", async () => res(GLB)), true);
  assert.equal(await probeGlb("/m.glb", async () => res("<!doctype html><html>")), false);
  assert.equal(await probeGlb("/m.glb", async () => res(GLB, false)), false);
  assert.equal(await probeGlb("/m.glb", async () => { throw new TypeError("network"); }), false);
});

test("resolveModel: stand-in until the delivered GLB exists, then the original automatically (no code change)", async () => {
  const c = getCharacter("egyptian_historian");
  assert.deepEqual(await resolveModel(c, async () => false), { url: c.standIn, status: "standin" });
  assert.deepEqual(await resolveModel(c, async (u) => u === c.model), { url: c.model, status: "original" });
});
