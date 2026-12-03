"""Source-reviewed data release derived from the frozen 1,067-recipe Ordinary replay."""

import argparse
import gzip
import json
from pathlib import Path

from app.data.ingestion.parsers import digest
from app.data.ingestion.wikibooks import plain
from research.everyday_sources import ordinary_release as ordinary
from research.everyday_sources import reviewed_release, second_replay
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import encoded, load

HERE = ordinary.HERE
KEY = ordinary.KEY
VERSION = "everyday-source-coverage-source-reviewed-release"
SNAPSHOT = "source-reviewed-catalog.json.gz"
REPORT = "source-reviewed-feasibility.json"
PARENT_PINS = {
    ordinary.SNAPSHOT: "21bfda03af0f8df237f5863ebe1de8c15caf26d11b7d84ab66d2648267bcc441",
    ordinary.REPORT: "a4dda109d3659fad5ac2ea10af39909957746b736c8db7981252cff065118c49",
}

# The external IDs are unique within the pinned parent. A missing or duplicated review fails replay.
RETAINED = frozenset(
    """
howtocook-9990afe9babe2653 howtocook-a1b0c1fdfc06567c
howtocook-92f286f58f84ff0a howtocook-4d2ca8f35f3b92a5 howtocook-d50d59c1ca77bcd1
howtocook-cf76d9b00d1d4cfd 464492 252226 457298 457151 14077 5710 464982 437407 457197
""".split()
)

# One disposition per source. A row can have several independently blocking findings.
HOLD_REVIEW = """
howtocook-2e80c786dc11857d|i2,s14|
The shopping list calls for light soy sauce, while s14 measures 50 ml of the named seasoning
味极鲜. Their equivalence is unresolved. The salt measure also contains both 5g and 匙.
Four other exact sauce measures were recovered, but this record cannot establish cook-now
eligibility.

howtocook-4a879c3b12a8a4ef|q1,q2|
Marine shrimp and prepared garlic sauce are served as unrestricted shrimp and garlic paste.

howtocook-9d5b2964d96ab532|q3,q9,s1|
Bird's-eye chili is served as any chili. The mustard or wasabi preparation is unclear. The
soaking water is approximate and does not include boiling water.

howtocook-1a65efb5c3b641c0|q5,q6,s3,s9|
The source specifies rapeseed oil, with no low-erucic canola designation. Egg salt is unmeasured
in addition to the later 2 g.

howtocook-02e515d6befb2d79|q7,q12,q15,s8|
Green chili is served as any chili, and the source's coriander powder does not explicitly
identify the seed.

howtocook-0250e6ee464f70c8|q3,i7,s9,s14,s16,s18|
Pointed chili is served as any chili, and the doubanjiang's bean base is unspecified. The frying
oil has a conditional extra addition.

howtocook-b9ce9dd134001c23|q1,q2,q3,q8,s1|
Cooked pine nuts are served as generic pine nuts, and the publisher's optional carrot is
required. The blanching water amount is separate from the slurry.

howtocook-bf3ccf273f058637|q2,q6,q9,s4|
Bird's-eye chili is served as any chili. Fragrant vinegar is narrowed to Zhenjiang without a
source designation. The sugar range includes omission.

howtocook-afde2c6a34186f7e|q7,s7,s8|
Chicken essence is served as any stock seasoning. The two water uses are unmeasured.

howtocook-54b72d4f7cf820fb|q1,q5,s4,s7,s8|
White tofu and chicken essence are served as generic tofu and stock seasoning. The oil top-up is
unmeasured.

howtocook-322c053e9c0d5664|q1,q6|
The green pepper variety and fragrant-vinegar origin are narrower in the catalog than in the
source.

howtocook-9aafc1145d54a0f4|q4,q5,q7,s2,s5,s6|
The soy sauce is 6 ml in the list and 10 ml in the sauce step. Salt and oil include separate
blanching additions.

howtocook-2a19546cdca86a1a|q7,q10,s4|
Chicken essence is served as any stock seasoning. The 350 ml broth water omits the slurry water.

howtocook-9190d44233e72745|q3,q4,q8,s2|
Separate red and green peppers are collapsed into any chili. Aged vinegar is named and the
method requires additional blanching water.

howtocook-598880791fadadb7|q2,q7,q10|
The green pepper variety is inferred and the separate bird's-eye chili is served as any chili.
The vinegar is aged vinegar.

howtocook-708eac43f7297750|q4,s3,s8|
The optional red pointed chili is served as any chili and its source label bypasses exclusion.

howtocook-e21f5bfb5fe6ef44|q5,q6,s2|
Sliced beef rolls are served as any beef. Potato is adjustable at the publisher's discretion.

howtocook-3edbafd077f73ff3|q14,q16,s2,s4,s7,s14|
Soybean paste is 5 g in the list and 5 ml in the method. The 700 ml braise omits separate
soaking and blanching water.

howtocook-aa59c235ffc20cda|i3,s9|
Pointed chili is narrowed to a particular green pepper. The source does not establish the
variety or the oil measure.

howtocook-36c6b1b2610cd383|q1,s2|
Chicken leg meat is narrowed to thigh. The publisher does not resolve thigh versus the rest of
the leg.

howtocook-b435c11c8067498b|q1,s1,s2,s5|
Dried laver is served as any dried seaweed. The 1.5 L soup water excludes soaking water.

howtocook-949bd05cd61f985d|q1,q5,q9,s3,s4,s6|
The source's sheep or goat meat term does not specify lamb. Two 1,000 ml water uses omit the
intervening rinse.

howtocook-238c08c29ddb1c4a|q3,s4|
MSG is the common name of the required monosodium glutamate and its exclusion is not enforced.

howtocook-c52f0bf257da0b3c|q1,q4,q5,s17,s23,s25,s26|
Required lean mince and optional fat mince are collapsed into one pantry line. The water display
omits the final 50 ml addition.

howtocook-e9ddad293a47544b|q2,q6,s2,s4|
The flour is inferred to be white wheat flour, and the list and method give different frying-oil
ranges.

howtocook-6aa1fa07f6c9c635|q6,s7,s8,s12|
The noodles' grain is inferred, and the pantry charges the full batch of scallion oil for one
portion using 15 ml.

howtocook-c638d9f85df8f09c|q4|
The source names Lao Gan Ma without specifying which product. The catalog accepts any chili
crisp.

210770|i3,i8,s8|
The Romano cheese link supports Pecorino Romano. Excluding Romano cheese still admits it, and
renaming would unblock Pecorino Romano. All-purpose flour has a second alias gap.

47816|i1,s1,s3|
Chicken pieces with recommended legs and wings do not establish bone-in pieces as the exclusive
pantry requirement.

404301|i5|
Refined rice wine is served as any rice wine and the qualifying source name bypasses exclusion.

370553|i1|
The source requires unsweetened almond milk, while the pantry accepts sweetened almond milk
under the same broad identity.

30691|i3,i8|
The publisher's red bell peppers and tomato sauce are served under broader or different pantry
labels.

173704|i2,s6|
The source calls for vegetable oil and unspecified pepper. The plain pepper exclusion bypasses
the catalog's qualifying name.

444569|i1,i6|
Green cabbage is served as any cabbage, and the literal cheese exclusion misses the generic
cheese line.

451064|i1,s1|
Extra-virgin olive oil is served as any olive oil, while the publisher's grade name bypasses
exclusion.

252225|i2|
The publisher names extra-virgin olive oil and that exclusion bypasses the olive oil line.

30168|i4,s5|
The method permits tamari or shoyu. Neither named exclusion is covered by the generic soy sauce
line.

24098|i4,i9|
The literal dashi and white radish exclusions bypass the dashi and daikon lines.

463002|i1,i2,i8|
Moong dal and jeera bypass exclusions, and the specified green chiles are served as any chili.

456521|i1,i4,s1,s3|
Dashi and white miso paste are source names which bypass literal ingredient exclusion.

240909|i1|
The publisher calls for a pickling cucumber, while the pantry accepts any cucumber.

447118|i1,i4|
Rapini and the source's crushed red pepper bypass the broccoli rabe and chili flake exclusions.

202116|i3,s1|
The mixed canned product is served under a different label, and the source links green chiles to
jalapenos.

103038|i5,i6,i10,i13,s1|
Chipotle chile, ancho chile and sea salt bypass their respective exclusions. The soak depth has
conflicting units.

221980|i5|
The source calls the cheese Muenster, a name which bypasses its exclusion.

167913|i1,s3|
All-purpose flour bypasses the plain flour exclusion. The method's oil is specified as a
tablespoon without a source metric amount.

8329|i6,i7,i10|
Red pepper is inferred to be ground red chili. Ground beef substitute and its example product
have unresolved names or composition.

462082|i1,i4|
The source names boneless breast halves and cayenne pepper flakes. The chili-flake line accepts
flakes of any chili.

200471|i1,i2|
Thick bone-in pork rib chops are served as any pork chop, and Chop Rub bypasses the seasoning-
blend exclusion.

198691|i4,i5,i6,i11|
Prawn, barbecued pork, scallion and unspecified pepper bypass their respective pantry
exclusions.

412243|i1,i10|
The source's optional spring onion bypasses the green onion exclusion. The oil is specifically
vegetable oil.

howtocook-93eb7c2440893496|q3,q8,s6|
The mustard or wasabi preparation is unclear. The method's alcohol amount depends on the
selected spirit.

howtocook-288b3f0b016a90e1|q4,q7,s3,s5|
Green pepper is accepted as any chili. The tomato-condiment term alone does not establish the
ketchup formula.

howtocook-c8feda2006c4d215|q2,q3,q4,s6|
Screw pepper, plain yogurt and a packet of unspecified masala are served under broader catalog
labels.

howtocook-3a4b1f2e6d2d06c0|q4,q5,s7,s8|
Chicken essence is served as any stock seasoning. The 10 ml water is conditional and separate
from the unmeasured main stages.

howtocook-eaaaaa89ddc317c1|i6,s3|
The optional Pixian doubanjiang is a specific product and its name bypasses the broad paste
exclusion.

howtocook-39425dec38664a3b|q7,q10,q11,s4,s5|
Chicken essence and tomato condiment are served under broader labels, fragrant vinegar is
narrowed to Zhenjiang, and the 50 ml water excludes the blanch, rinse and braise.

howtocook-6f41690d80c8a8b2|q1,q2,s1,s2|
The named A-choy leaf vegetable is served as asparagus lettuce, a name also used for the stem
crop celtuce.

howtocook-ba3ce0d2e7674607|q2,q10,s3,s6,s7|
Yangjiang douchi is served generically, and the listed 10 ml oil omits the hot-oil finish and
its scallion and sesame garnish.

howtocook-41754f839cbffa65|i1,i2,q1,q2,q9,s5|
Screw pepper and lean pork are served under broader names. The douchi name also differs.

howtocook-36958538b5b1ee45|q4,i11,i15,s2,s5|
Bird's-eye chili is served as any chili, optional chili powder is narrowed, and the source names
chicken essence.

baked-mostaccioli|i1,i2|
Fradiavolo sauce and mostaccioli rigati bypass their qualified canonical exclusions.

menemen|i1,s3|
Green pepper is intentionally unspecified as to variety, but its actual name bypasses exclusion.

spanish-tortilla|i3,i4|
The source calls for white onion and extra-virgin olive oil and the pantry serves broader
identities.

turkish-yogurt-soup|i3,s6|
The source only names flour and the pantry requires white wheat flour. The method's egg wording
is less specific than the inventory's yolk.

red-lentil-dahl|i5,i8,i9,i11,s5|
Mild Madras curry, plum tomatoes and cilantro bypass or broaden the selected identities. The 4
cups used do not resolve the listed 4–5 cup allowance.

209517|i1,i2,i8|
Thai bird chile and chile oil have unhandled source labels. The other oil is explicitly
vegetable oil.

207337|i2,i4|
Poultry Shake is a named seasoning blend, and generic flour is narrowed to white wheat flour.

108458|i2,i7|
Heavy cream is served as any cream, and the named cayenne exclusion can miss cayenne pepper.

224962|i1,i3|
The source identifies a large dark green and yellow cucumber and names jeera, which bypasses the
cumin seed exclusion.

77626|i1,i11,i14|
Toor daal, jeera and cilantro are named by the publisher and bypass their mapped ingredient
exclusions.

18238|i2,s1|
The source offers pickles or cucumber. It supports the pickle branch, but the actual pickle
label bypasses exclusion.

18236|i6,i7,s1|
The publisher's vinegar label bypasses culinary vinegar. The method uses water to consistency,
so 240 ml is not a definitive total.

18234|i3,i6,i8|
Green bell pepper, feta and vinegar bypass or are broader than the catalog's pantry identity.

446699|i2,i3,i6,i14,s7|
Crispy chilli in oil and cilantro bypass exclusions and red bell pepper is served without its
color. The source gives 5 tbsp of water with no source metric amount.

109334|i8,i9,i10,i15,i16,i18,s8|
Cilantro and the accents in jalapeño and crème fraîche bypass the stored names. Unspecified
finishing pepper also bypasses the pepper exclusion.

18247|i8,s2,s3,s4,s5|
Four explicitly optional publisher ingredients are required by the retained pantry, and white
beans are narrowed to dried.

201244|i2,i6|
Grill Seasoning for Chops and rice wine vinegar bypass the stored names.

howtocook-636808171f3d3a8b|q1,q16,q18,q21,s15,s19,s24|
Boneless leg meat is narrowed to thigh, coriander powder is inferred to be seed, and cream has
an optional extra amount.

howtocook-832e8ac5e9aae360|q1,q2,i11,s6|
Chicken legs are narrowed to drumsticks, preferred dry shiitake is served as fresh, and MSG
bypasses its exclusion.

howtocook-a4b59bbb98523c61|q4,q11,q15,s3,s4,s5|
Bird's-eye chili and chicken essence are served under broader names. The quantified slurry water
does not include blanching water.

howtocook-e511d3a4430aac99|q5,i6,s1,s3,s4,s5|
Unspecified ground pepper bypasses exclusion. The ginger and wine have both measured and
unmeasured uses.

47383|i7,s5,s11|
The fresh sushi rice is a cooked preparation and the literal sushi rice name bypasses exclusion.
Pan oil depends on the explicitly selected nonstick branch.

461728|i1,i4,i6,i8,i11|
Toovar, toor, togari, hing and jeera aliases bypass exclusions. The source does not specify red
chili or coriander seed in the named powders.

43383|i2,i9,i10|
The yoghurt has conflicting written volume measures, and pepper and dry mustard bypass their
canonical exclusions.

chicken-tomato-spinach-curry|i2,i7|
Virgin olive oil and red chilies are served as their broad families.

203805|i1,i5,i7,s3|
Skin-on coho fillets and unsalted butter are served without required form. The method also uses
separate grate oil.

32960|i1,i7,s3,s4|
Whole fish bypasses its qualified name. The 4 cups of broth water have no source metric amount.

449876|i5,i7,s1|
Pepper and vinegar bypass literal exclusion under the qualifying catalog names.

202317|i1,i2,i4|
Boneless skinless breasts and the named grill seasoning are served under broader identities. The
seasoning exclusion misses its publisher label.

howtocook-a294a849e9a5f7fe|q6|
Chicken essence is served as any stock seasoning.

113022|i2,i3,i8,i9,i12|
Scallion and nước mắm are publisher names that bypass exclusion. Sour bamboo is served under a
qualified fermented product name.

23143|i1,i4,i5,i13|
Chicken broth, mushrooms and garlic chili sauce bypass exclusions, and toasted sesame oil is
served as any sesame oil.

85651|i2,i8,s1,s2,s3,s4,s5|
Skin-removed chicken parts do not establish bone-in chicken. The generic pepper also bypasses
literal exclusion.

158109|i5,i11,i15|
Fresh coriander and the green bell pepper label bypass exclusion. Cubed chicken meat has no
specified cut and the qualified name misses chicken meat.

207546|i2,i6,s2,s7|
Ground beef amount is unresolved and the generic pepper exclusion fails. A measured rice-water
step is separate from unmeasured covering water.

128587|i6,i7,i8,i13|
Chicken broth, cilantro and Monterey Jack bypass exclusions. The source requires raw boneless
skinless chicken rather than an unspecified general chicken product.

204808|i1,i7|
Water-packed albacore is served as any canned tuna and extra-virgin olive oil as any olive oil.

180182|i10,s3|
Freshly ground pepper of unspecified color is narrowed to black pepper. Both pepper and pepper
(color unspecified) bypass exclusion.

479397|i3,i4,i9,i11,i12|
White or yellow onion, sweet paprika and spearmint become broad pantry entries. Generic pepper
and cilantro bypass exclusions.

476297|i13,i15,i18,i19,s7|
The publisher leaves coconut form unresolved. Grated coconut narrows it and coconut bypasses
exclusion. Generic flour and serving chutney also have unresolved forms.

113272|i3,i10,i14,i15|
Parmigiano-Reggiano, sea salt and unqualified pepper bypass exclusions. Extra-virgin oil and
homemade stock are served under wider names.

127703|i2,i3,i7,s4|
Low-sodium chicken broth, marinara and red pepper flakes bypass exclusions. The crouton form
needs confirmation from the selected source line.

205251|i2,i6,i7|
Extra-virgin olive oil is broadened. Lump crab meat and the common arugula alias rocket have
unhandled names.

37229|i4,i5,s1,s10|
Deli turkey and dressing bypass qualified labels. The bacon list says cooked while the method
starts by cooking bacon.

cochinita-pibil|i4,i13,i18,i19,s8|
Annatto paste, chile piquín, habanero chile, cilantro and fresh tortillas bypass exclusions.

frijol-con-puerco|i3,i6,i7,i9,i10,s4,s6,s8|
White onion, Mexican avocado and tortillas are served more broadly, while cilantro and the
alternate salsa wording bypass exclusion. The extra water is conditional.

128964|i3,i5,s6,s7|
Sesame seed oil and kosher salt bypass exclusions. The pantry serves salt without the specified
crystal form.

4989|i5,i6,i12,s8|
Generic chilli powder is narrowed to red chili. Madras curry powder and cilantro bypass
exclusion.

188298|i3,i6,i9,i10,i16|
Vegetable broth and cilantro bypass exclusions. Green bell pepper, crunchy unsweetened peanut
butter and the coriander form are unresolved in pantry matching.

3484|i2,i5,i10|
Green bell pepper and unspecified mushrooms have mismatched pantry labels.

45325|i2,s1,s3|
Moong dhal bypasses the split mung bean exclusion. The method water is ranged and separate from
soaking water.

119575|i1,i6,i7,i9|
Minced veal, breadcrumbs and generic pepper bypass exclusions. Source dual measures for crumbs
and cheese disagree.

159957|i6,i7,s6|
The standard accented crème fraîche label bypasses exclusion. Additional dill and lemon garnish
are separately unmeasured.

127011|i1,i2,i3,i5,i6|
Dried pasta, tinned sweetcorn, pesto and generic pepper bypass exclusions. The source specifies
plain cream cheese.

254772|i3,i9,s7|
Generic flour is narrowed to white wheat flour, and the generic pepper exclusion fails.

207274|i1,i7,i8,s2|
Salmon filets are served as any salmon, and the flour type is inferred. The 1 tbsp method
allocation is part of a 2 tbsp inventory, not an additional amount.

252224|i7,i8,n32|
Scallions and the publisher's soy sauce spelling bypass exclusion. The optional garnish options
introduce further aliases.

252233|i8,s3|
Salmon stock is served as any fish stock and its exclusion bypasses the generic pantry identity.

456865|i6,i13,s3|
Generic optional chile powder is narrowed to ground red chili. The source specifies vegetable
oil and permits a short-pasta variant.

132729|i5,i8,s3,s4|
Clear chicken broth is served as any chicken stock. The canned mushrooms are served only as the
pieces identity.

456835|i2,i6,i7,i12,i16,s1|
Red and green bell peppers are collapsed into one generic entry. The coriander form and the
separate rinsing water require care.

10428|i3,i5,i8,s5|
Bulghur, scallions and tahini bypass exclusions. The source requires the specific sesame
preparation.

138197|i4,i6,i9,i10|
Mushrooms, dillweed, generic pepper and vegetable broth bypass their mapped exclusions.

457281|i11,i12|
Generic pepper and literal mushrooms bypass the qualifying pantry names.
"""

CARP = ("howtocook", "howtocook-2e80c786dc11857d")
TOFU = ("howtocook", "howtocook-9990afe9babe2653")
CHIVES = ("howtocook", "howtocook-cf76d9b00d1d4cfd")
ZUCCHINI = ("howtocook", "howtocook-4d2ca8f35f3b92a5")
BURRITO = ("wikibooks", "252226")
MESIR = ("wikibooks", "457197")
SERVINGS = {
    ("howtocook", "howtocook-92f286f58f84ff0a"): (2, "一份正好够 2 个人吃"),
    ZUCCHINI: (2, "按照 2 人的份量"),
    BURRITO: (5, "| Servings = 5"),
    ("wikibooks", "5710"): (1, "| Servings = 1"),
}
OPTIONAL = {ZUCCHINI: {"tomato"}, MESIR: {"parsley", "injera"}}


def _source_text(source, locators):
    return "\n".join(source["locators"][ref[0]][int(ref[1:]) - 1] for ref in locators.split(","))


def _correct_admission(record, source):
    data = record["data"]
    key = KEY(data)
    lines = {line["canonical"]: line for line in data["ingredients"]}
    changes = []
    if key in SERVINGS:
        servings, quote = SERVINGS[key]
        assert quote in source["source_text"] and record["review"]["servings"] is None
        record["review"]["servings"] = servings
    if key in (TOFU, CHIVES):
        name, locators, amount, unit = (
            ("cornstarch", "q3,s2", "50", "g")
            if key == TOFU
            else ("cooking oil", "q3,s6", "10", "ml")
        )
        line = lines[name]
        assert line["original"] == _source_text(source, locators)
        assert line["unit"] == unit and line["quantity"] == ("60" if key == TOFU else "15")
        # The later step allocates part of the stated total.
        measure = line["original"].replace("\n", " / ")
        changes.append(
            dict(
                source=key[0],
                external_id=key[1],
                canonical=name,
                previous_quantity=line["quantity"],
                quantity=amount,
                unit=unit,
                quantity_source_locator=locators,
                quantity_source_text=measure,
            )
        )
        line.update(quantity=amount, source_measure=measure, quantity_source_locator=locators)
    if key == ZUCCHINI:
        assert "可选" in _source_text(source, "i3")
        lines["tomato"].update(
            source_locator="i3,q2",
            original=_source_text(source, "i3,q2"),
            source_measure=_source_text(source, "i3,q2").replace("\n", " / "),
        )
        data["name"] = "Zucchini and scrambled egg stir-fry with optional tomato"
    if key == BURRITO:
        assert (
            "corn/wheat" in _source_text(source, "i1")
            and lines["corn tortilla"]["selected_source_text"] == "corn"
        )
        data["name"] = "Smoked salmon and scrambled egg breakfast burrito on corn tortillas"
    if key == MESIR:
        assert "parsley or cilantro" in plain(_source_text(source, "i12")).lower()
        assert "injera or bread" in _source_text(source, "s11")
        old = "let stand a few minutes and top with parsley. Serve with injera."
        assert old in data["instructions"]
        data["instructions"] = data["instructions"].replace(
            old, "let stand a few minutes. If desired, garnish with parsley and serve with injera."
        )
    for name in OPTIONAL.get(key, ()):
        assert not lines[name]["is_optional"]
        lines[name]["is_optional"] = True
    record["quality"]["name"] = data["name"]
    content_hash = digest({k: v for k, v in data.items() if k != "content_hash"})
    for part in (data, record["quality"], record["review"], source):
        part["content_hash"] = content_hash
    return changes


def _derive(baseline):
    bundle, evidence, previous_holds = ordinary.load_bundle(baseline)
    parent_report = json.loads(
        reviewed_release.pinned(HERE / ordinary.REPORT, PARENT_PINS[ordinary.REPORT])
    )
    pinned = parent_report["operator_input"]
    for field, value in (
        ("bundle", bundle),
        ("evidence", evidence),
        ("held_source_keys", sorted(previous_holds)),
    ):
        if v3.hash_value(value) != pinned[f"{field}_sha256"]:
            raise ValueError(f"Ordinary input differs: {field}")
    reviewed_release.verify_input_files(pinned)

    sources = {KEY(source): source for source in evidence["sources"]}
    findings = {}
    for row in HOLD_REVIEW.strip().split("\n\n"):
        external_id, locators, reason = row.split("|", 2)
        assert external_id not in findings
        findings[external_id] = locators, " ".join(reason.split())
    candidates = {KEY(record["data"]): record for record in bundle["recipes"]}
    external_ids = {key[1] for key in candidates}
    assert len(candidates) == len(external_ids) == 140
    assert RETAINED.isdisjoint(findings) and RETAINED | findings.keys() == external_ids

    present = []
    new_holds = {}
    corrections = []
    for key, record in candidates.items():
        source = sources[key]
        assert source["original_sha256"] == reviewed_release.sha256(source["source_text"].encode())
        data = record["data"]
        assert data["original_source"]["sha256"] == source["original_sha256"]
        assert data["revision_url"] == source["revision_url"]
        for line in data["ingredients"]:
            assert line["original"] == _source_text(source, line["source_locator"])
            if selected := line.get("selected_source_text"):
                original = plain(line["original"]) if key[0] == "wikibooks" else line["original"]
                assert selected in original, (key, line["source_locator"])
        if key[1] in findings:
            locators, reason = findings[key[1]]
            assert all(_source_text(source, locator) for locator in locators.split(","))
            new_holds[key] = {"locators": locators.split(","), "reason": reason}
            continue
        if key in (TOFU, CHIVES, ZUCCHINI, BURRITO, MESIR) or key in SERVINGS:
            corrections.extend(_correct_admission(record, source))
        present.append(record)
    used = {line["canonical"] for row in present for line in row["data"]["ingredients"]}
    final = {
        **bundle,
        "correction_version": VERSION,
        "recipes": present,
        "reviewed_identities": [
            row for row in bundle["reviewed_identities"] if row["name"] in used
        ],
    }
    full_evidence = {**evidence, "correction_version": VERSION}
    return (
        final,
        full_evidence,
        previous_holds | new_holds.keys(),
        new_holds,
        corrections,
        parent_report,
    )


def load_bundle(baseline):
    """Return the corrected promotion bundle, all original publisher evidence and held keys."""
    bundle, evidence, held, _, _, _ = _derive(baseline)
    return bundle, evidence, frozenset(held)


def build():
    baseline, baseline_hash = load(v3.BASELINE)
    bundle, evidence, held, new_holds, corrections, parent_report = _derive(baseline)
    parent_raw = gzip.decompress(
        reviewed_release.pinned(HERE / ordinary.SNAPSHOT, PARENT_PINS[ordinary.SNAPSHOT])
    )
    parent, parent_hash = json.loads(parent_raw), reviewed_release.sha256(parent_raw)
    assert parent_hash == parent_report["payload_sha256"]
    assert baseline_hash == parent_report["baseline_payload_sha256"]
    snapshot, report = second_replay.replay(baseline, bundle)
    snapshot["environment"] = VERSION
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    frozen = json.loads(payload)
    for field in ("recipes", "ingredients"):
        assert frozen[field][: len(baseline[field])] == baseline[field]
    assert len(baseline["recipes"]) == 927 and report["prices_added"] == 0
    assert all(not row["prices"] for row in frozen["ingredients"][len(baseline["ingredients"]) :])
    old, new = (
        {KEY(row["import"]): row for row in data["recipes"][927:]} for data in (parent, frozen)
    )
    records = {KEY(record["data"]): record["data"] for record in bundle["recipes"]}
    sources = {KEY(source): source for source in evidence["sources"]}
    assert old.keys() - new_holds.keys() == new.keys() == records.keys()
    assert not held & new.keys() and held | new.keys() == sources.keys()
    before_names, after_names = (
        {
            row["ingredient"]["id"]: row["ingredient"]["normalized_name"]
            for row in data["ingredients"]
        }
        for data in (parent, frozen)
    )
    for key, row in new.items():
        prior = old[key]
        rid = row["recipe"]["id"]
        expected_recipe = {**prior["recipe"], "id": rid}
        if key in (ZUCCHINI, BURRITO):
            expected_recipe["name"] = records[key]["name"]
        if key in SERVINGS:
            expected_recipe["servings"] = SERVINGS[key][0]
        if key == MESIR:
            old_method = prior["import"]["data"]["instructions"]
            assert expected_recipe["instructions"].startswith(old_method)
            expected_recipe["instructions"] = (
                records[key]["instructions"] + expected_recipe["instructions"][len(old_method) :]
            )
        assert row["recipe"] == expected_recipe, (
            key,
            {
                field: (value, expected_recipe[field])
                for field, value in row["recipe"].items()
                if value != expected_recipe[field]
            },
        )
        assert row["tags"] == [{**tag, "recipe_id": rid} for tag in prior["tags"]]
        assert (
            row["import"]["data"]["curation"]["uncertain_restrictions"]
            == prior["import"]["data"]["curation"]["uncertain_restrictions"]
        )
        # Publisher-marked optional lines remain visible to explicit exclusions.
        assert {
            (after_names[line["ingredient_id"]], line["is_optional"]) for line in row["lines"]
        } == {
            (
                before_names[line["ingredient_id"]],
                line["is_optional"] or before_names[line["ingredient_id"]] in OPTIONAL.get(key, ()),
            )
            for line in prior["lines"]
        }
        assert (
            row["import"]["content_hash"]
            == records[key]["content_hash"]
            == sources[key]["content_hash"]
        )

    inventory = []
    ingredient_lines = 0
    method_lines = 0
    for item in parent_report["publisher_inventory"]:
        key = KEY(item)
        if key in new_holds:
            findings = new_holds[key]
            item = {**item, **findings, "status": "held", "ordinary_recipe_id": item["recipe_id"]}
            for field in ("recipe_id", "content_hash", "source_ingredient_lines"):
                del item[field]
        elif key in new:
            data = records[key]
            method_count = len([line for line in data["instructions"].splitlines() if line.strip()])
            assert method_count
            method_lines += method_count
            ingredient_lines += len(data["ingredients"])
            item = {
                **item,
                "ordinary_recipe_id": item["recipe_id"],
                "recipe_id": new[key]["recipe"]["id"],
                "content_hash": data["content_hash"],
                "source_method_lines": method_count,
                "method_sha256": reviewed_release.sha256(data["instructions"].encode()),
            }
        inventory.append(item)
    assert (
        ingredient_lines == report["measured_ingredient_rows"] + report["nullable_ingredient_rows"]
    )
    scenarios, serving = ordinary._serve(frozen, added=new)
    previous_ids = {old[key]["recipe"]["id"]: row["recipe"]["id"] for key, row in new.items()}
    baseline_ids = {row["recipe"]["id"] for row in baseline["recipes"]}
    for label, scenario in scenarios.items():
        prior_ids = set(parent_report["scenarios"][label]["ids"])
        assert set(scenario["ids"]) == (prior_ids & baseline_ids) | {
            previous_ids[rid] for rid in prior_ids & previous_ids.keys()
        }, label
    compressed = gzip.compress(payload, mtime=0)
    compressed = compressed[:9] + b"\x0a" + compressed[10:]
    report.update(
        correction_version=VERSION,
        baseline_payload_sha256=baseline_hash,
        reviewed_payload_sha256=parent_report["reviewed_payload_sha256"],
        ordinary_payload_sha256=parent_hash,
        payload_sha256=reviewed_release.sha256(payload),
        snapshot_file_sha256=reviewed_release.sha256(compressed),
        price_clock=baseline["captured_at"],
        exact_baseline_section_sha256={
            field: v3.hash_value(baseline[field]) for field in ("recipes", "ingredients")
        },
        existing_ingredient_rows=len(baseline["ingredients"]),
        existing_price_rows=sum(len(row["prices"]) for row in baseline["ingredients"]),
        new_ingredient_rows=len(bundle["reviewed_identities"]),
        unused_reviewed_identity_names=sorted(
            set(parent_report["unused_reviewed_identity_names"])
            | (set(before_names.values()) - set(after_names.values()))
        ),
        retained_source_ingredient_lines=ingredient_lines,
        retained_methods=len(new),
        retained_method_lines=method_lines,
        reviewed_parent_recipes=len(old),
        reviewed_parent_ingredient_lines=parent_report["retained_source_ingredient_lines"],
        diet_overlay=[
            {**change, "recipe_id": new[KEY(change)]["recipe"]["id"]}
            for change in parent_report["diet_overlay"]
            if KEY(change) in new
        ],
        publisher_inventory=inventory,
        held_sources=len(held),
        targeted_holds_absent=len(new_holds),
        inherited_holds_absent=len(held) - len(new_holds),
        source_archive_sha256=parent_report["source_archive_sha256"],
        quantity_corrections=[
            {
                **change,
                "recipe_id": new[KEY(change)]["recipe"]["id"],
            }
            for change in corrections
        ],
        held_carp_recovered_measures=[
            {"locator": "s14", "source_text": quote}
            for quote in ("50ml 料酒", "50ml 陈醋", "20ml 老抽调色", "5ml 蚝油提鲜")
        ],
        unresolved_procedural_measures=[
            {
                "source": CARP[0],
                "external_id": CARP[1],
                "locator": "s14",
                "source_text": "50ml 味极鲜",
                "reason": "The method names a style or product while i2 lists light soy sauce. "
                "The source does not identify the product precisely enough to bind its measure.",
            },
            {
                "source": CARP[0],
                "external_id": CARP[1],
                "locator": "s14",
                "source_text": "5g 匙盐",
                "reason": "The source contains both the gram token and a spoon character. "
                "The ambiguous transcription does not establish a single measure.",
            },
        ],
        reentry="Resolve the recorded finding against a pinned source and verify all affected "
        "pantry names, exclusions and cooking amounts before replay.",
        source_yields=[
            {"source": key[0], "external_id": key[1], "servings": count, "source_quote": quote}
            for key, (count, quote) in SERVINGS.items()
        ],
        serving_checks=serving,
        scenarios=scenarios,
        operator_input={
            "derivation": "research.everyday_sources.source_reviewed_release.load_bundle(baseline)",
            "bundle_sha256": v3.hash_value(bundle),
            "evidence_sha256": v3.hash_value(evidence),
            "held_source_keys_sha256": v3.hash_value(sorted(held)),
            "pinned_input_file_sha256": {
                **parent_report["operator_input"]["pinned_input_file_sha256"],
                **{
                    (HERE / name).relative_to(v3.ROOT).as_posix(): sha
                    for name, sha in PARENT_PINS.items()
                },
            },
            "baseline_recipes": 927,
            "admitted": len(new),
            "held": len(held),
            "publisher_rows": len(inventory),
            "total": len(frozen["recipes"]),
        },
    )
    return compressed, v3.canonical_bytes(report) + b"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    snapshot, report = build()
    for name, raw in ((SNAPSHOT, snapshot), (REPORT, report)):
        (args.output_dir / name).write_bytes(raw)
        print(f"{reviewed_release.sha256(raw)}  {name}")


if __name__ == "__main__":
    main()
