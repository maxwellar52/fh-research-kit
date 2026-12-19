---
name: "fh-research-sources"
description: "Research one ancestor through Claude in Chrome: FamilySearch relationship check, attached sources, and searches of the record sites the user picks. Saves the person's data JSON. Use for \"research John Smith ABCD-123\" or \"research this ancestor\"."
---

# Family history research: sources and relationship

> **Setup:** `<Researcher Name>` means the `researcher_name` in `genealogy_config.json` in the root of your Genealogy folder. Never tag, name or list that person in stories or People lists.

Use Claude in Chrome for this step. When the research is saved, go straight on to the fh-build-log skill (see the end). Stories belong to fh-write-story.

## Step 0: check the setup first

Before anything else, confirm all of these:

1. Claude in Chrome tools are available: tools named `mcp__claude-in-chrome__*`, or an `enable__mcp__claude-in-chrome` tool that turns them on. Load the ones you need in one ToolSearch call (`navigate`, `get_page_text`, `find`, `computer`, `javascript_tool`, `tabs_create_mcp`). If a different Chrome is connected, switch to it and say so in one line.
2. The Genealogy folder can be reached on the user's computer (the `genealogy_root` folder named in `genealogy_config.json`), with `_tools` and `_AAResearch_Tracker.xlsx` in its root.
3. The person's folder or json_data/ folder can be written to, so the findings can be saved.

If anything is missing, stop before doing any work. Do not run part of the skill, and do not save files anywhere else. Tell the user in two or three lines what is missing and that this skill needs the Claude desktop app with Claude in Chrome connected and the Genealogy folder linked. A cloud session or a claude.ai web chat can't reach the browser or the folder.

## Inputs

- The ancestor's name and FamilySearch PID, plus birth date and place if known.
- **FamilySearch is always searched.** It is the base site for all this work, so it is never offered as a choice. Every run does the relationship check, the attached sources (steps 1 and 2) and the FamilySearch records and tree searches in step 3, whatever else is ticked. Do not ask about it.
- **Other sites to search (tick boxes, by country).** Before any searching, unless the user has already named the sites, ask with the AskUserQuestion tool in two rounds. Before round 1, say in one line that FamilySearch is searched automatically.

  **Choices made in the FH Research Builder app.** When the request says "Sites chosen in the app, so don't ask again", the user has already ticked the boxes in the app's Research in Claude screen: use exactly those choices and ask no country or site questions. In that request, "countries:" lists the ticked countries; "sites: all sites for these countries" means every site on those countries' lists below; "sites:" followed by names means only those sites (each with its web address in brackets); "sites: none from the lists" means none of the listed sites; "also search:" lists site names or web addresses the user typed in, each searched with its own search form; "FamilySearch only, no other sites" means search no other site; "Australian states and territories:" lists the states ticked on the app's Australia page, each with its research website in brackets: search those state sites as well as Australia's nationwide lists ("none (nationwide sites only)" means no state site), and with "sites: all sites for these countries" search only the states named, never every state. Record the ticked countries in `countries_selected`, and every site searched (the listed sites by name, plus each "also search" entry as typed) in `sites_selected`. The app's site lists copy the table below (`SITES` in `_tools/fh_app.py`); when a site is added or changed here, change it there too.

  **Site lists by country** (each list is one question; put the site's web address in each option's description):

  | Country question | Sites |
  |---|---|
  | United States: records | Ancestry (ancestry.com), American Ancestors (americanancestors.org), Fold3 (fold3.com, military) |
  | United States: graves and newspapers | Find a Grave (findagrave.com), Newspapers.com (newspapers.com), Newspaper Archive (newspaperarchive.com), Chronicling America (loc.gov, free) |
  | England and Wales | Ancestry (ancestry.com), Findmypast (findmypast.co.uk), GRO (gro.gov.uk, birth and death indexes), Newspapers.com (newspapers.com, UK papers), Lancashire OPC (lan-opc.org.uk, Lancashire parish registers, free; only if the family lived in Lancashire) |
  | Scotland | ScotlandsPeople (scotlandspeople.gov.uk), Findmypast (findmypast.co.uk), Ancestry (ancestry.com) |
  | Ireland | IrishGenealogy.ie (irishgenealogy.ie, civil and church), Census of Ireland 1901/1911 (nationalarchives.ie), Findmypast (findmypast.ie), Ancestry (ancestry.com) |
  | France | Geneanet (geneanet.org), Filae (filae.com) |
  | Denmark | Danish Family Search (danishfamilysearch.com), Arkivalieronline (sa.dk, church books), Geneanet (geneanet.org) |
  | Germany | Archion (archion.de, Protestant church books), Matricula (matricula-online.eu, Catholic church books, free), CompGen (compgen.de, local family books and GEDBAS), Ancestry (ancestry.com, German collections) |
  | Sweden | ArkivDigital (arkivdigital.net, church books and household examination rolls), Riksarkivet (sok.riksarkivet.se, National Archives, census and records, free), Ancestry (ancestry.com, Swedish church records) |
  | Czech Republic: Prague, central, west and south Bohemia | Prague City Archives (katalog.ahmp.cz/pragapublica, Prague parishes), eBadatelna (ebadatelna.soapraha.cz, Central Bohemia), Porta fontium (portafontium.eu, West Bohemia), SOA Třeboň (digi.ceskearchivy.cz, South Bohemia) |
  | Czech Republic: north and east Bohemia, Moravia and Silesia | SOA Litoměřice (digi.soalitomerice.cz, North Bohemia), East Bohemian Archives (aron.vychodoceskearchivy.cz, Zámrsk), Acta Publica (actapublica.eu, Moravia), Zemský archiv Opava (archives.cz, Silesia and north Moravia) |
  | Australia: nationwide | Trove (trove.nla.gov.au, newspapers and gazettes, free), Ryerson Index (ryersonindex.org, death notices and funerals, free), Findmypast Australia (findmypast.com.au), Ancestry (ancestry.com.au, BDM indexes, electoral rolls, passenger lists) |
  | Australia: war and immigration | National Archives of Australia (recordsearch.naa.gov.au, service and immigration files, free), Australian War Memorial (awm.gov.au, rolls of honour and service, free) |
  | Australia: states and territories (1 of 2) | New South Wales (NSW) (https://www.nsw.gov.au/family-and-relationships/family-history-search, civil registration from 1856), Victoria (VIC) (https://www.bdm.vic.gov.au/research-and-family-history/search-your-family-history, from 1853), Queensland (QLD) (https://www.familyhistory.bdm.qld.gov.au/, from 1856*), Western Australia (WA) (https://www.wa.gov.au/organisation/department-of-justice/the-registry-of-births-deaths-and-marriages, from 1841) |
  | Australia: states and territories (2 of 2) | South Australia (SA) (https://www.genealogysa.org.au/, from 1842), Tasmania (TAS) (https://libraries.tas.gov.au/, from 1838), Northern Territory (NT) (https://nt.gov.au/law/bdm/search-births-deaths-and-marriages-records, from 1870), Australian Capital Territory (ACT) (https://www.accesscanberra.act.gov.au/, from 1930) |

  **Lancashire OPC (lan-opc.org.uk) is searched only when the person or their family (parents, spouse, children) lived in Lancashire**, as shown by the tree, the attached sources or records found in this run (Lancashire includes places now in Greater Manchester, Merseyside and Cumbria's Furness and Cartmel). Even when it is ticked or "All sites for these countries" is chosen, skip it when no one in the family was in Lancashire and list it in Searches performed as "not searched – no Lancashire connection". When a Lancashire place turns up later in the run, go back and search it. Search the parish's baptisms, marriages and burials by name and years; it is free and needs no sign-in.

  \* Queensland was originally part of New South Wales. Some states also have church records predating civil registration.

  **Round 1 (one call, four questions):**
  1. "Which countries did <name> live in? (1 of 3)", `multiSelect: true`: United States, England and Wales, Scotland.
  2. "Which countries did <name> live in? (2 of 3)", `multiSelect: true`: Ireland, France, Denmark.
  3. "Which countries did <name> live in? (3 of 3)", `multiSelect: true`: Germany, Sweden, Czech Republic (description: Bohemia, Moravia and Czech Silesia, part of Austria before 1918), Australia (description: nationwide sites, then pick the states).
  4. "Search every site for the ticked countries, or pick them?", single choice: "All sites for these countries" (the same as clicking the country name) or "Let me pick sites".

  Pre-fill nothing, but in the question text name the countries the known places point to (for example "Places found: Staffordshire, Ohio, Pennsylvania").

  **Round 2 (only if "Let me pick sites"):** ask one question per country list above, for the ticked countries only, each with `multiSelect: true`. The United States and the Czech Republic have two lists each; Australia has four. **Australia's states are always asked**, even with "All sites for these countries": when Australia is ticked, ask the two "Australia: states and territories" questions (in round 2, or straight after round 1 if there is no round 2), and search only the states ticked. Ask at most four questions per call; if more are needed, make a second call straight after.

  If the user picks "All sites for these countries", search every site on the ticked countries' lists. A site that appears under more than one ticked country (Ancestry, Findmypast, Newspapers.com, Geneanet) is searched once, covering all those countries. The "Other" box on each question lets the user type in a site that isn't listed; search it too, using its own search form. If the AskUserQuestion tool isn't available, show the country lists as one numbered list in chat (countries numbered 1–10, sites as 1.1, 1.2 …) and ask the user to reply with country numbers, site numbers or both. Don't search until the user has chosen.

  Record the choices in the data JSON file as `countries_selected` and `sites_selected` (FamilySearch is not listed, since it is always searched). On a re-run, show the tick boxes again and say which countries and sites were chosen last time. If the user says "same as last time", use the recorded lists.
- **Places.** Note where the person lived across their whole life (county, state or country), including anywhere they moved to. Use these places to narrow searches in step 3.
- Use the spellings given. If the user corrects a name, use the corrected spelling everywhere.

## Steps

1. **Relationship check.** Open the person's FamilySearch page and click View My Relationship. Report the relationship exactly as FamilySearch shows it, for example "3rd great-grandfather" or "husband of 2nd great-aunt", and record it under Identification.
   - If any relationship is shown, never say we are not related. Say "direct ancestor" only when the path runs straight up the line.
   - If no relationship is shown, write "Not Related (FamilySearch, View My Relationship, accessed <date>)".
   - If the view can't be opened, write "Relationship not checked" and give the reason. Never write "Not Related" unless FamilySearch was checked.
   - The result decides the folder, so pass it on to fh-build-log.

2. **Attached sources.** Open the person's Details and Sources tabs. List each attached source. For sources attached with RecordSeek, open each one and read its record URL and the Ancestry text in its Notes. (RecordSeek is the user's Chrome tool for copying a record into a FamilySearch source. Claude never uses it; ignore its button in Chrome.) Do this on every run and never reuse an earlier check. When a record found in step 3 is already attached (same FamilySearch ark, or the same Ancestry, Newspapers.com, Find a Grave or Findmypast record behind a RecordSeek link), list it once, mark it Y and use the record's own URL, even if the tree's title for it is different. "Attached in FS?" answers one question: is this record already in FamilySearch? It is Y when the record is attached as a source to anyone in the user's tree (the target, a spouse, child or parent, living or deceased) or is a Memory on any of them. Write "Y" when it is on the target, "Y (on <Name> (<PID>))" when it is on another person, or "Y (Memory on <Name>)" when it is a Memory. Write N only when it is in FamilySearch nowhere. Never put a problem in this column (attached to the wrong person, not tagged, still to move): the column stays Y, and the problem goes in the source's Findings / Notes and in Tree Actions. So when a record belongs to the spouse, a child or a parent, check their Sources tab too (living people included) before marking it N. **Duplicates (D).** When a source is attached to the person, from any site (FamilySearch, Ancestry, Findmypast or another), any other copy of the same record is a duplicate if it gives no new information (the same names, dates, places and reference). That includes a copy on another site and a second index entry for the same event on the same site. Mark the copy "D (duplicate of S<n>)", where S<n> is the attached source (the FamilySearch one if more than one copy is attached), keep its URL and citation, and write "Same entry as S<n>; no new information." in its notes. D goes in the column even when the copy is also attached with RecordSeek. If the copy adds anything (a different reading of a date or name, a full name, an address, the registration district, a household member the attached source leaves out), it is not a duplicate: mark it Y or N as usual and say in its notes what it adds. Never leave a copy as N with "duplicate" or "same entry" in its notes: it is either D or, if it adds something, Y or N with what it adds. **Shared FamilySearch records.** A FamilySearch indexed record that names more than one person (a marriage index with both partners, a census or 1939 household, a baptism with child and parents) is one record: attaching it from one person's entry attaches it to everyone in it who is in the tree. So on the husband it can open at the wife's entry (for example "Mary Smith, England and Wales, Marriage Registration Index" on her husband John, with John listed under Spouses), and that is correct. Mark the log source Y, say "Shared record: attached as <other person>'s entry, which lists <target> as <role>", and never suggest detaching it or attaching the target's own entry instead. `match_sources.py` counts it as attached. **Shared records.** RecordSeek can attach one record to every person named in it (a 1939 or census household, a couple, a child and parents). A RecordSeek source whose "Name" field or title is another person is still correctly attached when its Notes name the target (Spouse, Household Members, Father, Mother, Child…, a woman under her married name too): mark it Y, say "Shared household record: <main person>'s entry; its Notes name <target> as <role>", and never suggest detaching it; at most suggest tagging it. Only a record that does not name the target at all is a wrong attachment. `match_sources.py` reports this in its "PEOPLE IN RECORDS WITH NOTES" section.

3. **Searches.** Search FamilySearch (records and tree) and every site the user ticked, and record each search in the Searches performed list, including searches that found nothing:
   - Search only FamilySearch and the ticked sites. Do not search any other site, and do not list other sites in Searches performed.
   - Search each site once per name (see "Married women" below). If the person lived in more than one country, cover every place they lived in that one search session.
   - Narrow every search: exact name (plus known spelling variants), birth year ±5 years, and the county, state or country where the person lived.
   - **Married women.** For a woman who married (any spouse in the tree, or a married name in her FamilySearch Alternate Names), run two searches on every site, FamilySearch included, and record each one as its own row in Searches performed:
     1. **Maiden name**: her birth surname, birth year ±5, and her birth county or the place she married. This finds her baptism and marriage.
     2. **Married name**: her husband's surname as {last} in the search links, birth year ±5, her death year when known, and the places she lived after marrying. This finds censuses, burials, death indexes, probate and newspaper notices. Use the death-year field in this search, not in the maiden-name one.
     If she married more than once, search under each married surname, using the years and places of that marriage. If a married name is the same as her maiden name, search once.
   - **Husband and children.** Run one more search per site on her husband's name, with the years of the marriage, to find household records (censuses, the 1939 Register) that list her under him. Don't search each child separately: their baptisms and burials usually name her as mother, so check the children's attached sources in FamilySearch (step 2) instead, and list any that name her.
   - Names in files stay as they are: the married name is used only for searching, never in `name`, `file`, folder names, `header_line` or `footer`.
   - Report every relevant record, including ones behind paywalls.
   - If a site can't be searched, mark it "not searched" with the reason.
   - One try per blocked site. If a site shows a CAPTCHA, a sign-in page, an error or a blank results page, try once only, mark it "not searched" with the reason, and move on.
   - If a site shows the user is signed out, search it anyway, note "appears signed out", and tell the user at the end.
   - Read search results as text, not screenshots, and read only what is needed: just the result rows (at most the first 20), not the whole page. Take a small screenshot only when the text can't be read another way.

   **Search links.** Open these links directly instead of filling in search forms.
   Replace {first}, {last}, {birth}, {death} with the person's details (spaces as +).
   If a link doesn't give results, use the site's form once and tell the user the link needs fixing.

   | Site | Link |
   |---|---|
   | FamilySearch records | https://www.familysearch.org/search/record/results?q.givenName={first}&q.surname={last}&q.birthLikeDate.from={birth-1}&q.birthLikeDate.to={birth+1}&q.deathLikeDate.from={death}&q.deathLikeDate.to={death} |
   | FamilySearch tree | https://www.familysearch.org/search/tree/results?q.givenName={first}&q.surname={last}&q.birthLikeDate.from={birth-1}&q.birthLikeDate.to={birth+1} |
   | Ancestry | https://www.ancestry.com/search/?name={first}_{last}&birth={birth}&death={death} |
   | Find a Grave | https://www.findagrave.com/memorial/search?firstname={first}&lastname={last}&birthyear={birth}&birthyearfilter=1&deathyear={death}&deathyearfilter=exact |
   | Findmypast | https://www.findmypast.co.uk/search/results?firstname={first}&lastname={last}&yearofbirth={birth}&yearofbirth_offset=1 |
   | Geneanet | https://en.geneanet.org/fonds/individus/?nom={last}&prenom={first} |
   | Newspapers.com | https://www.newspapers.com/search/?query=%22{first}%20{last}%22&dr_year={death-1}-{death+1} |
   | Fold3 | https://www.fold3.com/search?keywords={first}+{last} |
   | American Ancestors | https://www.americanancestors.org/search/database-search?firstname={first}&lastname={last}&fromyear={birth-5}&toyear={death}&location={state or country} |
   | Chronicling America | https://www.loc.gov/collections/chronicling-america/?q={first}+{last}&fa=location_state:{state, lower case} (searches can time out; one try) |
   | Australian state sites (NSW, VIC, QLD, WA, SA, TAS, NT, ACT) | use each site's own historical index search, by name and years; most show index entries free and sell certificates. Ryerson Index, Trove, National Archives of Australia and Australian War Memorial: use the form (no tested link yet) |
   | Lancashire OPC | use the site's own search form (no tested link yet) by surname and years, or browse the parish once known; only when the family lived in Lancashire |
   | Newspaper Archive, Filae, ScotlandsPeople, IrishGenealogy.ie, Census of Ireland, Danish Family Search, Arkivalieronline, Archion, CompGen, ArkivDigital, Riksarkivet | use the form (no tested link yet) |
   | Matricula | no name index: browse the parish's church books once the parish is known; otherwise mark "not searched – parish unknown" |
   | Archion | paid pass needed to view images; if blocked, note "appears signed out" |
   | ArkivDigital | subscription needed to view images; search by parish (församling) once known; if blocked, note "appears signed out" |
   | GRO | use the form (sign-in needed; no search links) |
   | Czech archives (Prague City Archives, eBadatelna, Porta fontium, SOA Třeboň, SOA Litoměřice, East Bohemian Archives, Acta Publica, Zemský archiv Opava) | free church books (matriky), no name index: once the parish (farnost) is known, browse its books only in the archive that covers that region; otherwise mark "not searched – parish unknown". Records are mostly in Latin, German or Czech, and places have German and Czech names (for example Budweis / České Budějovice); search both. Some sites ask for a free account; if blocked, note "appears signed out" |

   **Re-runs.** If json_data/data_<Full Name>.json already exists, this is a re-run. Still do steps 1 and 2 in full. For step 3, search any newly ticked sites, any site (FamilySearch included) that was "not searched" or failed last time, and any search a new fact calls for (a new name, date or place). Carry the other earlier searches forward unchanged, with their original access dates, and say in the Searches performed list that they were carried forward from the earlier run. On a re-run for a married woman whose earlier run has no married-name search on a ticked site (the Searches performed list shows only her maiden name for that site), run the married-name and husband searches for that site now. That counts as a search a new fact calls for.

4. **Confidence and conflicts.** Give each fact one of three ratings: Proven, Probable or Possible. Note any conflicting evidence.

   **Same-name check.** Always test whether another person of the same name is mixed into this profile. Look for: (1) marriages that overlap (a new spouse while an earlier one is still alive); (2) different fathers (or mothers) named for the person in marriage or baptism records; (3) the person in two different households in the same census; (4) birth years or places that don't fit one life (ages more than about 3 years apart across records, or a birthplace that changes); (5) other tree profiles with the same name, birthplace and years: Possible Duplicate hints, records shown as "Attached in Tree to" someone else, and the FamilySearch tree search in step 3. Save the result as `same_name_check` (see step 7): each sign found, one short line with its evidence (for example "Two different fathers named: William (1856, 1862 marriages), James (1857)"), or an empty `signs` list when none were found. Don't sort the people out here: when there are signs, the log's warning asks the user to make a Same-Name Study (the app's button), which does that. If a `Same-Name Study_` file is already in the person's folder, put its file name (no extension) in `study`.

   **Group the sources by person when there are signs.** Also give `people`: one entry per person of this name the research can tell apart, the target first, for example [["A", "My John – son of William Smith and Mary Jones"], ["B", "John, son of James Smith and Ann Brown"]] (label each by parents or spouse, the clue that tells them apart). Add a 7th item to every source row: the key of the person it belongs to, or "?" when it could belong to more than one of them or to none (never guess). Then, from `Genealogy/_tools`, run `python3 regroup_sources.py "<json>"` (a dry run that shows the new order), then the same with `--apply`. It puts the sources in person order, renumbers them and changes every S reference in the data file to match, so write the rest of the data file with the old numbers first and run it last, just before the log is built. The log's Sources table then shows a heading row for each person. With no signs, leave out `people` and the 7th item.

5. **Citations.** Use FamilySearch-style citations with the access date, for example: "Ohio, County Births, 1841-2003," database, FamilySearch (URL : accessed 1 Nov 2026).

6. **Scope.** **Living people.** A living person the user adds to FamilySearch is private to the user: only the user can see and edit the profile, its PID and its sources until the person is marked deceased. So treat them like anyone else in the tree: open and read their pages, name them with their PID in the log, count sources attached to them, and suggest attaching records to them. Tag living people in Memories and attach records to them exactly as for deceased people. FamilySearch warns that Memories attached to a living person's profile could be seen by anyone; the user knows this and wants living people included. Research the target ancestor only. Offer to create logs for spouses or children found along the way. Never edit FamilySearch. Suggest changes only; the user makes them.

7. **Save.** Write the findings to json_data/data_<Full Name>.json in the person's folder, with the date on the header line.
   - **Folder** (create it if needed, reusing an existing surname folder): `Genealogy/Family Research Logs/<Surname> Family/<Full Name> <PID>/`. If step 1 found no relationship, use `Genealogy/Family Research Logs/XXNot in my line/<Full Name> <PID>/`. A spouse related by marriage goes under their own surname's Family folder. Never add a married name in parentheses to a name: not in folder, file or JSON names, nor in `name`, `file`, `header_line` or `footer`.
   - **Archived people.** If the person's folder is not in Family Research Logs, look in the archive beside the Genealogy folder: `Genealogy Archive/Family Research Logs/<Surname> Family/<Full Name> <PID>/` (only on the computer with the main copy). If it is there, stop and ask the user to restore them first (Restore on the app's Show Archive tab). Never make a second folder for them.
   - **Fields** (the build scripts read exactly these; tables are lists of rows):
     - `name`, `pid`, `birth`, `death`, `burial`, `research_date`, `places`, `countries_selected`, `sites_selected`
     - `file`: "Log_<Full Name>, <birth year>–<death year>" (name and date rules as in fh-build-log)
     - `header_line`, `summary`, `footer` ("<Full Name> • <PID> • Research Log <date>"), `sources_note`, `tree_intro`: text
     - `identification`: [field, details] · `vital_events`: [event, date, location and evidence] · `spouses`: [name, marriage date and place / notes] · `children`: [name, identification and notes]
     - `sources`: [#, full citation, URL, Attached in FS? (Y/N/D), date accessed, findings / notes]
     - `notes`: [heading, [paragraph, …]] · `searches`: [site / collection, search terms ("—" if none), result] · `tree_actions`: [title, [step, …]] (when there are same-name signs, the target first: what stays with them and comes in, then what moves out, then fixes to the other men's profiles; in `spouses` and `children`, the target's own family first and wrongly attached people last)
     - `same_name_check`: {"checked": "<date>", "signs": ["…", …], "people": [[key, label], …] (only with signs), "study": "<Same-Name Study file name, only if one exists>"}. With `people`, each `sources` row has a 7th item: its person's key, or "?". The log shows it just after the summary: a shaded warning when there are signs, one plain line when `signs` is empty.
     - `tracker_entry`: {"Name", "PID", "FamilySearch URL", "Birth", "Death", "In my line?", "Log file", "Folder", "Status", "Log date", "Superseded copy", "Story date"} ("Story date" is empty until a story is made). "Name" is the name without any married name in parentheses ("Ellen Brown", not "Ellen Brown (Taylor)"), and so are all names and file names.
   - Every URL must be a full https link. Put a space, not punctuation, straight after a URL where you can.

## Next: build the log

When the JSON is saved, say so in one line and go straight on to the fh-build-log skill for this person. Do not ask whether to build the log. Stop after saving only if the user said "research only" (or "don't build the log") when asking for the research; then tell them to say "build the log" when ready. If fh-build-log can't run here (for example, no way to run the scripts), say the research is saved and that the next step is "build the log" in the Claude desktop app.
