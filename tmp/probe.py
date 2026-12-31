import os,requests,json
H={"Authorization":"Bearer "+os.environ["OPENALEX_API_KEY"]}
D="from_publication_date:2025-01-01,to_publication_date:2026-12-31,"
def g(name,f,by="primary_location.source.id"):
    r=requests.get("https://api.openalex.org/works",params={"filter":D+f,"group_by":by},headers=H,timeout=90);j=r.json()
    if r.status_code!=200: print("##",name,r.status_code,j.get("message","")[:200]);return
    print("##",name,j["meta"]["count"],[(x["key_display_name"][:40],x["count"]) for x in j["group_by"][:30]])
fin="primary_topic.subfield.id:2003,"
g("corp journals","primary_location.source.issn:0929-1199|0165-4101|0021-8456|0001-4826|2046-9128|1042-9573|0046-3892|0927-538X|2045-9920|2164-5744|1380-6653|1572-3089|0165-1889|1354-7798|0923-6082")
g("mgmt sci fin",fin+"primary_location.source.issn:0025-1909")
g("nber",  "primary_location.source.issn:0898-2937"); g("nber fin",fin+"primary_location.source.issn:0898-2937"); g("nber type","primary_location.source.issn:0898-2937","type")
g("ssrn all","primary_location.source.issn:1556-5068"); g("ssrn fin",fin+"primary_location.source.issn:1556-5068"); g("ssrn fin abs",fin+"has_abstract:true,primary_location.source.issn:1556-5068"); g("ssrn types",fin+"primary_location.source.issn:1556-5068","type")
g("ssrn year",fin+"primary_location.source.issn:1556-5068","publication_year")
g("fed/bis etc",fin+"type:report|preprint")
for q in ["market maker liquidity provision","ETF authorized participant arbitrage"]: g("q "+q,fin+"title_and_abstract.search:"+q)
JF="0022-1082|0304-405X|0893-9454|0022-1090|1572-3097|1469-7688|0095-4918|1386-4181|0378-4266|0927-5398"
g("license",f"primary_location.source.issn:{JF}","best_oa_location.license"); g("kr license",fin+"institutions.country_code:KR","best_oa_location.license")
r=requests.get("https://api.openalex.org/works",params={"filter":D+f"primary_location.source.issn:{JF},best_oa_location.license:cc-by","per_page":2,"select":"title,best_oa_location,primary_location"},headers=H).json();print(json.dumps(r["results"],ensure_ascii=False)[:2500])
r=requests.get("https://api.openalex.org/works",params={"filter":D+fin+"primary_location.source.issn:1556-5068","per_page":5,"sort":"publication_date:desc","select":"title,publication_date,type,has_fulltext,best_oa_location"},headers=H).json();print(json.dumps(r,ensure_ascii=False)[:2500])
