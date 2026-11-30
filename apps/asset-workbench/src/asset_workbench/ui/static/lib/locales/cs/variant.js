// @ts-check
"use strict";

// A variant of a picture in Czech (make from canvas 2026-11-15, 2A + 2B): the make list's entry,
// the edit dialog in its variant mode (shared/edit_modes.ts, shared/variant_prompt.tsx), the jobs
// pill's words, and the row a variant becomes in generate (app/variant_generate.ts,
// stages/prompts/use_offer.ts). A variant is "varianta", the writer "pisatel". One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the make list and the dialog ------------------------------------------------
  "a variant…": "varianta…",
  "a variant of {what}": "varianta: {what}",
  // ---- what the words are (shared/edit_words.tsx) ----------------------------------
  "what you write": "co píšeš",
  "say what to change": "říct, co změnit",
  "rewrite its prompt": "přepsat jeho prompt",
  "an instruction to the edit pipeline: what to change, the rest stays": "pokyn pro pipeline úprav: co změnit, zbytek zůstane",
  "the prompt that made it is filled in; change what should differ": "je vyplněný prompt, ze kterého vznikl; změň, co se má lišit",
  "takes one picture: each picture has its own prompt": "bere jeden obrázek: každý obrázek má vlastní prompt",
  "they wait in assets, linked to what they were made from": "počkají v podkladech, propojené s tím, z čeho vznikly",
  "render {n} variants": { one: "vykreslit {n} variantu", few: "vykreslit {n} varianty", other: "vykreslit {n} variant" },
  "choose a pipeline and write the prompt": "vyber pipeline a napiš prompt",
  "rendering {n} variants. Carry on; they are followed in the title bar.": {
    one: "Vykresluji {n} variantu. Pokračuj v práci; sleduje se v titulní liště.",
    few: "Vykresluji {n} varianty. Pokračuj v práci; sledují se v titulní liště.",
    other: "Vykresluji {n} variant. Pokračuj v práci; sledují se v titulní liště.",
  },
  "the variants failed: {why}": "varianty selhaly: {why}",
  "see the variants…": "zobrazit varianty…",
  "variant · {name}": "varianta · {name}",
  "open in generate →": "otevřít v tvorbě →",
  "the picture and this prompt as a row of generate's prompts, to change and render there": "obrázek a tento prompt jako řádek promptů v tvorbě, kde je změníš a vykreslíš",
  // ---- its prompt ------------------------------------------------------------------
  "prompt · the words that made it; change what should differ": "prompt · slova, ze kterých vznikl; změň, co se má lišit",
  "what the picture shows, and what should differ": "co je na obrázku a co se má lišit",
  "its prompt could not be read; write what the picture shows": "jeho prompt se nepodařilo načíst; napiš, co je na obrázku",
  "reading its prompt…": "načítám jeho prompt…",
  "the picture goes in as the source; no prompt came with it, so write what it shows": "obrázek jde dovnitř jako zdroj; žádný prompt s ním nepřišel, tak napiš, co na něm je",
  "the picture goes in as the source; the prompt of the picture it was edited from is filled in": "obrázek jde dovnitř jako zdroj; vyplněn je prompt obrázku, ze kterého byl upraven",
  "the picture goes in as the source; its own prompt is filled in": "obrázek jde dovnitř jako zdroj; vyplněn je jeho vlastní prompt",
  "back to its prompt": "zpět k jeho promptu",
  "ask the writer for a varied prompt": "požádat pisatele o pozměněný prompt",
  "there is no prompt to draft from; write what the picture shows first": "není z čeho navrhovat; nejdřív napiš, co je na obrázku",
  // ---- what each picture gets, and generate's knobs (variant canvas VA) --------------
  "← the render · edited": "← render · upravuje se",
  "another picture…": "jiný obrázek…",
  "what {what} gets": "co dostane {what}",
  "choose another picture": "vybrat jiný obrázek",
  "a reference; left empty, it is taken out": "reference; prázdná se vynechá",
  "the render again, as a reference": "render znovu, jako reference",
  "a render": "render",
  "as the source": "jako zdroj",
  "left empty, the results are the size of the picture that goes in": "prázdné: výsledky mají velikost obrázku, který jde dovnitř",
  "random seeds": "náhodné seedy",
  "{what} changed": "změněno: {what}",
  // ---- the longest side sent (canvas R2) -----------------------------------------
  "longest side sent": "nejdelší strana při odeslání",
  "{n} px": "{n} px",
  "kept for this pipeline": "pamatuje se pro tuto pipeline",
  "kept for this pipeline · a Qwen edit keeps the character best with 1024 px or less going in; what comes back is the size sent unless size back says another": "pamatuje se pro tuto pipeline · úprava Qwen drží postavu nejlépe, když dovnitř jde 1024 px nebo méně; zpět přijde odeslaná velikost, pokud velikost zpět neříká jinou",
  "kept for this pipeline · a Qwen edit keeps the character best with 1024 px or less going in": "pamatuje se pro tuto pipeline · úprava Qwen drží postavu nejlépe, když dovnitř jde 1024 px nebo méně",
  "sent at {n} px": "odesláno v {n} px",
  "{from} → sent at {to}": "{from} → odesláno v {to}",
  "size back": "velikost zpět",
  "as sent": "jako odeslaný",
  // ---- a variant as a row of generate ----------------------------------------------
  "no pipeline takes a picture; import one in the game's pipelines": "žádná pipeline nebere obrázek; importuj nějakou v pipelinách hry",
  "a variant is row {row}: its picture as the source, its prompt as the words. Change them, then render.": "Varianta je řádek {row}: její obrázek jako zdroj, její prompt jako slova. Změň je a pak vykresli.",
  "render it": "vykreslit",
  "opens the prompts step with this prompt added, and this picture as its source when the pipeline takes one; you launch it from there": "otevře krok promptů s přidaným tímto promptem a s tímto obrázkem jako zdrojem, když ho pipeline bere; spustíš ho odtamtud",
};
