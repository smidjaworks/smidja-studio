// @ts-check
"use strict";

// A setting's help in Czech (ui/help_tip.tsx, its words where a "?" is used) and the guide in the
// app (panels/guide_drawer.tsx, the palette's "open the guide"). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- HelpTip and the guide drawer ------------------------------------------
  "read more in the guide →": "víc v průvodci →",
  "about {setting}": "o nastavení {setting}",
  "guide": "průvodce",
  "the guide": "průvodce",
  "open in a window": "otevřít v okně",
  "close the guide": "zavřít průvodce",
  "open the guide": "otevřít průvodce",
  "the docs and the guide, in a drawer": "dokumentace a průvodce v postranním panelu",
  // ---- moving about the guide, searching it, the guide as a place ------------
  "open as a page →": "otevřít jako stránku →",
  "move about the guide": "pohyb v průvodci",
  "the guide's start": "začátek průvodce",
  "search the guide": "hledat v průvodci",
  "{n} places say “{query}”": { one: "{n} místo říká „{query}“", few: "{n} místa říkají „{query}“", other: "{n} míst říká „{query}“" },
  "nothing in the guide says “{query}”": "nic v průvodci neříká „{query}“",
  "the guide could not be read": "průvodce se nepodařilo přečíst",
  "the docs and the guide's runs": "dokumentace a běhy průvodce",
  "the docs and the guide's runs, each with its video": "dokumentace a běhy průvodce, každý se svým videem",
  "help for this place": "nápověda k tomuto místu",
  "help for this place ({key})": "nápověda k tomuto místu ({key})",
  "forward": "dopředu",
  "go to the guide": "přejít do průvodce",
  "the docs and the guide's runs, as a place": "dokumentace a běhy průvodce jako místo",
  // ---- what a "?" notes about this case --------------------------------------
  "This pipeline has none: choose another, or write it into the prompt.": "Tato pipeline žádný nemá: vyber jinou, nebo ji napiš do promptu.",
  // ---- render options ---------------------------------------------------------
  "start from its seed": "začít od jeho seedu",
  "snap to its colours": "přichytit k jeho barvám",
  "skip the prompt enhancer": "přeskočit vylepšovač promptu",
  // ---- the guide's help lines -------------------------------------------------
  // What a "?" says: each line is written once, as `> help: …` under its heading in
  // docs/guide/src/, and docs/guide/build.py writes them all to docs/guide/html/help.json. Below
  // this mark, exactly those lines and nothing else (tests/ui/test_guide_places.py): a line
  // changed in the guide is a key changed here, in the same commit.
  "The movement is split into as many parts as you ask for frames, and each part gives the frame that shows it best. A movement that loops is picked from one round of it.": "Pohyb se rozdělí na tolik částí, kolik chceš snímků, a každá část dá snímek, který ji ukáže nejlépe. Pohyb ve smyčce se vybírá z jednoho kola.",
  "How the seed changes from one image to the next: increment adds one, fixed keeps it, random draws a new one.": "Jak se seed mění od jednoho obrázku k dalšímu: increment přičte jedničku, fixed ho drží, random vylosuje nový.",
  "How often the seed changes: for every image, once for each prompt, or once for the whole run.": "Jak často se seed mění: u každého obrázku, jednou pro každý prompt, nebo jednou pro celý běh.",
  "Adds the colours to the end of every prompt as words. It works with every pipeline; a model may follow it loosely.": "Přidá barvy slovy na konec každého promptu. Funguje s každou pipeline; model se jimi ale může řídit volně.",
  "Sends a strip of the colours as the picture the pipeline reads. Only a pipeline with a source picture titled “palette” takes it.": "Pošle pruh barev jako obrázek, který pipeline čte. Vezme ho jen pipeline se zdrojovým obrázkem nazvaným „palette“.",
  "After the render, every pixel moves to its nearest palette colour: exact colours, at the cost of smooth shading. The render as it was is kept beside it.": "Po renderu se každý pixel posune na nejbližší barvu palety: barvy přesně, za cenu plynulého stínování. Původní render zůstane vedle.",
  "The colour asked for behind the character, so it is easy to remove afterwards, or the background the picture has now.": "Barva, o kterou se za postavou žádá, aby šla potom snadno odstranit, nebo pozadí, které má obrázek teď.",
  "The colour asked for behind the subject, so it is easy to remove afterwards. A prompt that names its own background keeps it.": "Barva, o kterou se za námětem žádá, aby šla potom snadno odstranit. Prompt, který pojmenuje vlastní pozadí, si ho nechá.",
  "A big picture is sent to the pipeline smaller, its longest side this long. A Qwen edit keeps the character best with 1024 px or less going in; your picture stays as it is.": "Velký obrázek se pipeline pošle menší, s nejdelší stranou takto dlouhou. Úprava Qwen drží postavu nejlépe, když dovnitř jde 1024 px nebo méně; tvůj obrázek zůstane, jak je.",
  "The first result starts from the seed the picture was made with, and the others follow it, so the results stay closest to the picture.": "První výsledek začne od seedu, se kterým obrázek vznikl, a další ho následují, takže výsledky zůstanou obrázku nejblíž.",
  "Every result is moved to the source picture's colours, so it keeps them exactly, at the cost of smooth shading.": "Každý výsledek se převede do barev zdrojového obrázku, takže je drží přesně, za cenu plynulého stínování.",
  "A pipeline such as a Qwen-Image 2.1 edit has a model rewrite the instruction before every picture. Skipped, your words go as they are, and it is faster.": "Pipeline jako úprava v Qwen-Image 2.1 nechá model před každým obrázkem přepsat pokyn. Když ho přeskočíš, tvoje slova jdou tak, jak jsou, a je to rychlejší.",
  "Each clip is rendered at the canvas's size. Give the character room to reach or jump; the picture is never scaled or cut.": "Každý klip se vykreslí ve velikosti plátna. Dej postavě místo, kam sáhnout nebo skočit; obrázek se nikdy nezmenšuje ani neořezává.",
  "Smooth is for video frames and soft-edged art: the outline fades out and the backdrop's tint is taken out of it. For pixel art try pixel, since smooth smears its blocks.": "Smooth je pro snímky videa a grafiku s měkkými okraji: obrys se prolne a odstín pozadí se z něj vytáhne. Na pixel art zkus pixel, protože smooth jeho bloky rozmaže.",
  "How the background is told from the sprite. Smooth fades the edge, pixel and halo keep it hard, checker clears a painted checkerboard, and outline keeps whatever a dark outline closes in.": "Jak se pozadí rozezná od spritu. Smooth okraj prolne, pixel a halo ho nechají ostrý, checker smaže namalovanou šachovnici a outline nechá, co uzavírá tmavý obrys.",
  "Pixel is for pixel art on a flat colour: the same match as smooth, but every pixel stays or goes, so the blocks keep hard edges. If a pale ring is left around the sprite, try halo.": "Pixel je pro pixel art na jednolité barvě: stejná shoda jako u smooth, ale každý pixel buď zůstane, nebo zmizí, takže bloky drží ostré okraje. Když kolem spritu zůstane světlý lem, zkus halo.",
  "Halo is pixel with a clean-up: the pale ring a hard cut leaves is repainted in the sprite's own colours. Try it when pixel leaves a rim; if the ring is wider, raise its width.": "Halo je pixel s úklidem: světlý lem, který ostrý řez nechá, se přemaluje vlastními barvami spritu. Zkus ho, když pixel nechá lem; když je lem širší, zvyš jeho šířku.",
  "Checker is for a picture whose backdrop is the grey and white squares a generator paints for \"transparent\": both colours go. If the edge is a single colour, use pixel or smooth instead.": "Checker je pro obrázek, jehož pozadí tvoří šedé a bílé čtverce, které generátor maluje místo „průhledné“: zmizí obě barvy. Když má okraj jedinou barvu, použij raději pixel nebo smooth.",
  "Outline is for a sprite with a closed dark outline on a busy or graded backdrop: everything outside the outline goes, whatever its colour. If the outline has gaps the backdrop leaks in; on a flat colour, pixel or smooth is simpler.": "Outline je pro sprite s uzavřeným tmavým obrysem na pestrém nebo přechodovém pozadí: zmizí všechno vně obrysu, ať má jakoukoli barvu. Když má obrys mezery, pozadí proteče dovnitř; na jednolité barvě je jednodušší pixel nebo smooth.",
  "Frames that look alike, one after another, are gathered into runs, and each run offers one frame. The frames the runs offer are the suggestion.": "Snímky, které po sobě jdou a vypadají stejně, se seskupí do běhů a každý běh nabídne jeden snímek. Snímky, které běhy nabídnou, jsou návrh.",
  "A frame blurrier than the frames near it, such as one a quick move smeared, is never suggested. A run made only of such frames offers nothing.": "Snímek rozmazanější než snímky kolem něj, třeba ten, který rozmazal rychlý pohyb, se nikdy nenavrhne. Běh jen z takových snímků nenabídne nic.",
  "Finds the stray pixels a background removal leaves: background still on the sprite's edge, loose specks, pinholes and single odd colours. You see each one marked before anything is taken out.": "Najde zatoulané pixely, které zůstaly po odstranění pozadí: pozadí na okraji spritu, volné tečky, dírky a jednotlivé cizí barvy. Než cokoli zmizí, vidíš každý nález označený.",
  "Selects pixels by a rule instead of by hand: band takes the sprite's edge, mismatch the fringe a background removal left on it, outside the empty ring around it.": "Vybírá pixely podle pravidla místo ručně: pás vezme okraj spritu, nesoulad lem, který na něm nechalo odstranění pozadí, vně prázdný prstenec kolem něj.",
  "Band takes the sprite's edge: every visible pixel up to width steps from the see-through ones. Use it to erase, darken or recolour the whole outline at once.": "Pás vezme okraj spritu: každý viditelný pixel nejvýš tolik kroků od průhledných, kolik říká šířka. Hodí se ke smazání, ztmavení nebo přebarvení celého obrysu naráz.",
  "Mismatch takes the edge pixels that look unlike the pixels just inside them: the pale fringe or halo a background removal leaves. Erase them and the edge is clean.": "Nesoulad vezme okrajové pixely, které se nepodobají pixelům hned za nimi: světlý lem nebo svatozář, kterou nechá odstranění pozadí. Smaž je a okraj je čistý.",
  "Outside takes the see-through pixels around the sprite, up to width steps away. Fill them with a colour to draw a new outline.": "Vně vezme průhledné pixely kolem spritu, nejvýš tolik kroků daleko, kolik říká šířka. Vyplň je barvou a nakreslíš nový obrys.",
  "What the pictures on edit's selection rules show: your frame with what each rule would take lit, or each rule on a little sample sprite that never changes.": "Co ukazují obrázky pravidel výběru v úpravách: tvůj snímek se zvýrazněným tím, co by každé pravidlo vzalo, nebo každé pravidlo na malém vzorovém spritu, který se nikdy nemění.",
  "On: every clip you open starts muted, and turning the sound on for one clip does not carry to the next.": "Zapnuto: každý otevřený klip začne ztlumený a zapnutí zvuku u jednoho klipu nepřejde na další.",
  "On: a clip you point at in a grid plays aloud at the shared volume, but stays silent while something else is playing.": "Zapnuto: klip, na který ukážeš v mřížce, hraje nahlas se společnou hlasitostí, ale mlčí, dokud hraje něco jiného.",
  "What this copy runs on and where it keeps things, read from your computer and sent nowhere; copy details puts it all on the clipboard for a bug report.": "Na čem tahle kopie běží a kam si co ukládá, přečtené z tvého počítače a nikam neposlané; zkopírovat podrobnosti to celé dá do schránky pro hlášení chyby.",
  "Which of the set's versions go: the ticked ones are removed with their frames, and a locked one stays, with the reason, because something still uses it.": "Které verze sady odejdou: zaškrtnuté se smažou i se svými snímky a zamčená zůstává, s důvodem, protože ji ještě něco používá.",
};
