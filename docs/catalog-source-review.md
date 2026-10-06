# CraveWise 0.4 catalog source review

Reviewed on 2026-10-06 against the official-feed inventory for 2026-10-02 through 2026-10-05: 61 Taichung product columns and 921 distinct non-null MOA trade names. This is a targeted culinary review, not approval of the entire inventory. `T` means `taichung`; `M` means `moa-trade`. Aliases are exact source strings, including spaces and spelling.

| Review result | Count |
| --- | ---: |
| Targeted source/product pairs reviewed | 83 |
| Accepted pairs | 57 |
| Accepted aliases for existing ingredients | 25 |
| Accepted aliases for 17 new food identities | 32 |
| Rejected direct aliases | 26 |
| Previously identified mapping gaps reviewed | 12 |
| Existing gaps with accepted aliases | 11 |
| Existing gap still unresolved (`basil`) | 1 |

These are identity-review counts, not measured price coverage after promotion. The unchanged synthetic fixture has 74 ingredient/unit pairs and 100 recipes. The 17 additions below belong to the explicitly promoted operational catalog; recipe-specific additions are outside this count. Active/current official coverage must be measured separately after catalog promotion and synchronization.

## Existing ingredient aliases

All 25 aliases below are MOA trade products in grams. Named cultivars can share a generic cooking identity without creating duplicate pantry entries; this does not promise equal flavor, maturity, or retail availability.

| Canonical ingredient | Accepted exact labels | Culinary basis and primary evidence |
| --- | --- | --- |
| apple | `蘋果-富士進口`, `蘋果-金冠` | Fuji and Golden Delicious apples; raw purchased fruit. [TARI apple catalogue](https://www.npgrc.tari.gov.tw/data/download/048-%E8%98%8B%E6%9E%9C%20Apple.pdf) |
| chili | `辣椒-紅小`, `辣椒-朝天椒`, `辣椒-青小` | Fresh hot peppers; heat varies. Mild cooking-pepper labels remain unapproved. [Taoyuan agricultural guidance](https://www.tydares.gov.tw/ws.php?id=10739) |
| ginger | `薑-老薑`, `薑-嫩薑`, `薑-粉薑` | Maturity stages of fresh ginger; `粉薑` here is not dried ginger powder. [MOA ginger material guide](https://fae.moa.gov.tw/theme_data.php?id=1795&sub_theme=material&theme=topics) |
| green bean | `敏豆-白豆`, `敏豆-醜豆`, `敏豆-粉豆` | Tender common-bean pods (*Phaseolus vulgaris*). [MOA bean guide](https://fae.moa.gov.tw/map/food_item.php?id=119&type=AS01), [MOA common-bean account](https://www.moa.gov.tw/ws.php?id=9688) |
| lettuce | `萵苣菜-結球萵`, `萵苣菜-蘿美`, `萵苣菜-進口 結球萵`, `萵苣菜-進口 蘿美` | Named iceberg/romaine leaves; stem lettuce and unspecified varieties are deferred. [MOA lettuce guide](https://fae.moa.gov.tw/map/food_item.php?id=316&type=AS01) |
| mushroom | `洋菇` | Button mushroom only; other named mushrooms retain separate identities. [MOA button-mushroom account](https://fae.moa.gov.tw/theme_data.php?id=5774&sub_theme=event_result&theme=news) |
| parsley | `巴西利` | Curled parsley (*Petroselinum crispum*), distinct from cilantro. [MOA herb catalogue](https://kmweb.moa.gov.tw/theme_data.php?id=64&theme=herbs) |
| pumpkin | `南瓜-圓形`, `南瓜-木瓜形` | Edible cooking pumpkins; raw purchased mass, without peeled/seeded yield. [MOA pumpkin guide](https://fae.moa.gov.tw/map/food_item.php?id=405&type=AS01) |
| spinach | `菠菜-角葉`, `菠菜-圓葉` | Ordinary cultivated spinach; water spinach is separate. [MOA spinach guide](https://fae.moa.gov.tw/theme_data.php?id=4536&sub_theme=knowledge&theme=topics) |
| sweet potato | `甘薯-臺農57號`, `甘薯-臺農66號` | Established edible-root cultivars, excluding leaves. [MOA sweet-potato guide](https://fae.moa.gov.tw/theme_data.php?id=4463&sub_theme=knowledge&theme=topics) |
| tomato | `番茄-牛番茄`, `番茄-黑柿` | Large cooking tomatoes. `牛番茄` supplements legacy `牛蕃茄`; cherry tomatoes are deferred. [MOA tomato guide](https://fae.moa.gov.tw/map/food_item.php?id=87&type=AS01) |

Existing `basil` remains unresolved. MOA distinguishes Taiwanese cooking basil from sweet basil used in Italian dishes. `九層塔` is accepted only as the new `taiwanese basil`, preserving the existing pasta ingredient's meaning. [MOA basil comparison](https://fae.moa.gov.tw/theme_data.php?id=1835&sub_theme=knowledge&theme=topics), [MOA children's food guide](https://kids.moa.gov.tw/theme_data.php?id=312&sub_theme=food&theme=kids_school).

## Seventeen new operational identities

All use `g`. Only shelled edamame receives `contains-soy`; the others have no positive constituent tag in the current restriction vocabulary. Empty tags are not an allergy certification. The names in `杏鮑菇` do not imply abalone or almond constituents. Whole vegetable/fruit mass does not establish peeled flesh, juice volume, cooked yield, package size, or minimum checkout quantity.

| Identity | Accepted source labels | Scope and primary evidence |
| --- | --- | --- |
| bok choy | T: `青江白菜`; M: `青江白菜-大梗`, `青江白菜-小梗` | Non-heading green-stemmed Chinese cabbage. [MOA guide](https://fae.moa.gov.tw/map/food_item.php?id=28&type=AS01) |
| napa cabbage | T: `結球白菜(山東白)` | Heading Chinese cabbage; imported MOA variants remain unapproved. [MOA guide](https://fae.moa.gov.tw/map/food_item.php?id=94&type=AS01) |
| daikon | T: `蘿蔔`; M: `蘿蔔-矸仔`, `蘿蔔-梅花` | Fresh white radish root. [MOA guide](https://fae.moa.gov.tw/theme_data.php?id=4746&sub_theme=knowledge&theme=topics), [Taipei market root-product codebook](https://www.tapmc.com.tw/Pages/Market/Rhizome) |
| water spinach | T: `蕹菜(空心菜)`; M: `蕹菜-大葉`, `蕹菜-小葉`, `蕹菜-水蕹菜` | *Ipomoea aquatica*, tender leaves/stems. [MOA agricultural reference](https://kmweb.moa.gov.tw/redirect_files.php?id=309661) |
| loofah | T: `絲瓜`; M: `絲瓜` | Fresh immature cooking fruit, excluding dried cleaning sponge. [MOA guide](https://fae.moa.gov.tw/map/food_item.php?id=96&type=AS01) |
| winter melon | M: `冬瓜-白皮`, `冬瓜-青皮` | Raw cooking fruit, excluding sweetened tea. [MOA guide](https://fae.moa.gov.tw/theme_data.php?id=4598&sub_theme=knowledge&theme=topics) |
| bitter melon | M: `苦瓜-白大米`, `苦瓜-青大米`, `苦瓜-翠綠` | Ordinary cultivated cooking forms; mountain varieties deferred. [MOA guide](https://fae.moa.gov.tw/theme_data.php?id=1803&sub_theme=knowledge&theme=topics) |
| taro | M: `芋-檳榔心芋` | Cooking corm, excluding stems and calla lilies. [Taipei root-product codebook](https://www.tapmc.com.tw/Pages/Market/Rhizome) |
| lotus root | M: `蓮藕`, `蓮藕-進口` | Fresh rhizome, excluding lotus seed. [Taipei root-product codebook](https://www.tapmc.com.tw/Pages/Market/Rhizome) |
| celery | M: `芹菜-西洋芹菜` | Western stalk celery; thin-stemmed oriental/unspecified imported celery deferred. [TARI celery catalogue](https://www.npgrc.tari.gov.tw/NPGRC/data/download/004-%E8%8A%B9%E8%8F%9C%20Celery.pdf) |
| lemon | T: `檸檬`; M: `雜柑-檸檬`, `雜柑-無子檸檬` | Whole fruit, excluding juice, limes, and golden/Meyer lemon. [MOA citrus guide](https://fae.moa.gov.tw/files/topics/3022/A02_2.pdf) |
| shiitake mushroom | M: `濕香菇` | Fresh shiitake; dried form requires separate identity. [MOA mushroom guide](https://fae.moa.gov.tw/theme_data.php?id=4495&sub_theme=knowledge&theme=topics) |
| enoki mushroom | M: `金絲菇-金針菇` | Fresh enoki, excluding daylily buds called `金針`. [MOA mushroom guide](https://fae.moa.gov.tw/theme_data.php?id=4495&sub_theme=knowledge&theme=topics) |
| king oyster mushroom | M: `杏鮑菇` | *Pleurotus eryngii*, separate from button mushroom. [TARI cultivation report](https://www.tari.gov.tw/scholars/100up/2-%E6%8A%80%E8%A1%93%E6%9C%8D%E5%8B%99/%E7%AC%AC89%E6%9C%9F/3.pdf) |
| garlic chive | M: `韭菜-白頭`, `韭菜-青頭` | Green Chinese garlic-chive leaves/stems; flowers/yellow chives excluded. [MOA guide](https://fae.moa.gov.tw/map/food_item.php?id=149), [MOA English names](https://www.moa.gov.tw/theme_list.php?keyword=chives&sub_theme=common_agri&theme=dictionary&type=vegetables) |
| edamame | M: `毛豆-豆仁` | Fresh shelled green soybeans only; `contains-soy`. Pods cannot supply shelled grams. [MOA English names](https://www.moa.gov.tw/theme_list.php?sub_theme=common_agri&theme=dictionary&type=vegetables) |
| taiwanese basil | M: `九層塔` | Taiwanese cooking basil, separate from existing sweet basil and holy basil. [MOA comparison](https://fae.moa.gov.tw/theme_data.php?id=1835&sub_theme=knowledge&theme=topics) |

## Twenty-six rejected direct aliases

The following exact source labels remain unmapped to the tempting target identity. They are recorded in `REJECTED_PRICE_PRODUCTS`; all other unapproved strings also remain unmapped. Grouping below preserves the 26 distinct source/product-pair count.

| Source | Exact rejected labels | Reason |
| --- | --- | --- |
| M | `休市` | Market status, not food. |
| M | `LA百合-橙`, `玫瑰`, `海芋-紅`, `紅薑花`, `檸檬綠文心蘭` | Ornamental cut flowers/orchid; labels do not establish food-grade petals, taro corm, ginger rhizome, or lemon fruit. |
| M | `敏豆-翼豆`, `薑-薑黃` | Winged bean and turmeric are distinct from common green bean and ginger. |
| M | `南瓜-觀賞` | Ornamental pumpkin is not approved as an edible cooking pumpkin. |
| M | `甘薯葉`, `芋-芋莖`, `蓮藕-蓮子` | Leaves, stems, and seeds are different edible parts from the root/corm/rhizome. |
| M | `蘿蔔-櫻桃`, `蘿蔔-甜菜根`, `蘿蔔乾` | Cherry radish, beetroot, and dried radish do not inherit fresh daikon identity. |
| M | `毛豆-豆莢` | Pod mass does not price shelled edamame without an applicable shelling factor. |
| M | `韭菜-韭菜花`, `韭菜-韭菜黃` | Flowers and blanched yellow preparation differ from green garlic-chive leaves. |
| M | `豌豆-豌豆苗`, `芽菜類-豌豆芽`, `豌豆-甜豌豆` | Shoots, sprouts, and edible pods do not establish shelled pea mass. |
| M | `雜柑-黃金檸檬` | Golden/Meyer lemon has a distinct culinary profile. |
| T | `肉雞`, `土雞` | Whole chicken does not directly establish boneless breast/thigh mass or cut value. |
| T | `虱目魚`, `金目鱸` | Whole fish does not directly establish generic white-fish fillet identity or mass. |

Conditional target rejections are not counted again: `九層塔` is accepted for Taiwanese basil but rejected for existing `basil`; `杏鮑菇` is accepted for king oyster but rejected for generic `mushroom`; `檸檬` is accepted as whole lemon but rejected for `lemon juice` in ml. The accepted-food evidence above and the [Taipei product codebooks](https://www.tapmc.com.tw/Pages/Market/Rhizome) establish the relevant edible part; source-name substring similarity is insufficient for acceptance.

## Units, price priority, and provenance

Exact regional conversion accepts explicitly documented `台斤`/`臺斤` as 600 g. BSMI distinguishes this from `市斤` at 500 g; a bare `斤` does not establish locale. Existing kg-to-g and L-to-ml conversions remain exact metric conversions. No new density is approved. [BSMI weighing guidance](https://www.bsmi.gov.tw/wSite/EpaperView.jsp?ctRootId=56&no=8), [MOA corroboration](https://kmweb.moa.gov.tw/knowledgebase.php?func=&id=159454&type=12907).

The only activated derived factor is Taichung `雞蛋` to `egg/piece`: **60 g per whole shell egg**, from the MOA Food Balance Table standard in use since 2009. For a published 600 g quote the piece estimate is price divided by 10. Actual graded eggs vary approximately 42–72 g; this is a standard-unit estimate, not an observed price per egg. Shell discard, carton size, yolk/white/liquid egg, and other species are not inferred. [MOA 2023 Food Balance Table](https://eng.moa.gov.tw/upload/files/eng_web_structure/2505782/BB_B01_112.pdf), [MOA egg grading explanation](https://fae.moa.gov.tw/theme_data.php?id=860&sub_theme=knowledge&theme=topics).

Conversion uses the parent's unrounded native-price total: `native_price_sum × 60 / (sample_count × native_quantity)`, rounded upward once to cents. It retains the parent fingerprint, original source/product/date/quantity/raw-row evidence, registry version, factor source/link, arithmetic, and limitations. Derived references never chain conversions.

Selection order is compatible **direct official > reviewed standard-unit estimate > reviewed edible-yield estimate > synthetic fallback**. Within an evidence class, retail precedes wholesale, then newest timestamp and deterministic fingerprint. A direct wholesale quote therefore precedes a retail conversion proxy. Official observations and daily references must have compatible units/currency, valid finite amounts, and a source date from today through 30 days ago; future and stale official prices are excluded. Daily references must also remain current. Historical synthetic fallback remains eligible when no usable official evidence exists.

## Edible-yield candidates declined

TFDA discard percentages describe removed parts of a sampled food; nutrient values describe 100 g of edible material. An authoritative percentage needs the same initial preparation and gross-weight basis as the market quote. [TFDA dataset 8543](https://data.gov.tw/dataset/8543), [TFDA export](https://data.fda.gov.tw/data/opendata/export/20/json), [TFDA methodology](https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f637744876252406610).

| Candidate source to target | Evidence considered | Why no factor is active |
| --- | --- | --- |
| M `玉米-甜軟殼`, `玉米-超甜白` to corn kernels | TFDA raw sweet corn A0400301 discard 38.7% implies 0.613 edible fraction, but starting husk state is unspecified. [MEXT raw sweet corn](https://fooddb.mext.go.jp/details/details.pl?ITEM_NO=6_06175_7) gives 50% discard; [MEXT removed-parts table](https://www.mext.go.jp/kaigisiryo/content/20201126-mxt_kagsei-00143_05.pdf) identifies husk/silk/cob. [Tainan agronomy study](https://kmweb.moa.gov.tw/redirect_files.php?id=674927&theme=knowledgebase) reports cultivar-dependent husk shares. | `甜軟殼` is a cultivar/market category, not proof of dehusking. Quote and study starting forms cannot be matched; no minimum ear weight is known. |
| M `落花生-生`, `落花生-熟` to peanut kernels | TFDA C1705101/C1705201/C1705301 already describe kernels with null discard rates. [USDA ERS](https://ers.usda.gov/data-products/food-availability-per-capita-data-system/food-availability-documentation) uses 0.75 for farmer-stock statistics; [TARI shelling trial](https://www.tari.gov.tw/df_ufiles/Engineering/No688_%E9%9B%B2%E8%BE%B2%E8%99%9F%E7%89%8CHC-PS300%E5%9E%8B%E8%90%BD%E8%8A%B1%E7%94%9F%E7%A8%AE%E5%AD%90%E5%89%9D%E6%AE%BC%E6%A9%9F.pdf) reports machine/crop-specific recovery. | Raw/cooked labels leave shell state, moisture, and preparation unresolved. A statistical or machine-specific recovery factor cannot establish this food's shelling yield. |
| T `肉雞`, `仿雞`, `土雞` to chicken breast/thigh | [TLRI study](https://www.tlri.gov.tw/view.php?id=1225&print=Y&subtheme=&theme=livestock_research) reports dressing 74.3–78.1%, breast 19.0–21.8%, bone-in leg 27.4–28.4%. [TLRI cut definition](https://www.angrin.tlri.gov.tw/NewBreed/2014/TLKT-07_data.pdf) defines breast with skin/bone relative to carcass. | Live/dressed preparation, breed, and minimum bird mass are unknown; bone-in cuts differ from operational boneless ingredients. Charging the whole bird to one cut also omits the value of other usable cuts. |
| T `吳郭魚`, `金目鱸`, `虱目魚` to generic white-fish fillet | [Taiwan government tilapia report](https://m3.nvri.gov.tw/module/pagecontent/pagefile/728.pdf) gives preparation-dependent recovery of 31–41%. TFDA J0412001 discard 60.7% starts from fish already descaled/gutted. | Generic recipes do not specify species or trim. Whole-market preparation differs from sampled preparation; minimum fish mass and allocation to other usable parts are unknown. |

All four yield conversions remain inactive. No guessed flesh yield, shelling factor, mass/volume density, or whole-item acquisition weight is introduced. Published gross quotes remain evidence; unsupported operational targets retain explicit synthetic fallback. Water also retains its small synthetic fallback: the enabled agricultural feeds do not price potable grocery water, and utility tariff tiers do not supply a compatible ingredient acquisition quote.

## Operational boundary

Version-controlled mappings and reviewed manifests define eligible identities and factors. Catalog promotion is explicit and transactional; importing modules, starting the API, or running daily synchronization must not discover or silently seed new ingredients, recipes, or conversion factors. The recommendation path uses database evidence and performs no live source fetches. New ingredient fallbacks are explicitly synthetic and never reported as official observations.

Reviewed recipes with uncertain dairy/soy status require the 0.4 uncertainty guard before activation. Development can promote them into an isolated local SQLite database and verify the 0.4 API. A shared database served by the earlier API can stage quarantined imports, but must not activate these recipes until its runtime enforces the same constraints. Local promotion proof does not establish shared activation or measured coverage.
