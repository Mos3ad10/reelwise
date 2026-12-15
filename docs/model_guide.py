from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from pypdf import PdfReader

path = "output/pdf/Reelwise_Preprocessing_and_Recommendation.pdf"
c = Canvas(path, pagesize=(595,842))
c.setTitle("Reelwise | Data preprocessing and recommendation model")
ink, teal, gray = "#102C45", "#006F68", "#42586B"

def line(x,y,s,size=11,color=ink,bold=False):
    font = "Helvetica-Bold" if bold else "Helvetica"
    assert x+c.stringWidth(s,font,size)<555, s
    c.setFillColor(color)
    c.setFont(font,size)
    c.drawString(x,y,s)

def page(n,title,source):
    global y
    line(46,792,"REELWISE    /    RECOMMENDATION SYSTEM",10,teal,True)
    line(510,792,f"0{n} / 03",10,teal,True)
    line(46,743,title,26,ink,True)
    c.setStrokeColor("#AAC8C8")
    c.line(46,61,549,61)
    line(46,40,source,9,gray)
    y=709

def para(s):
    global y
    for row in simpleSplit(s,"Helvetica",11.5,501):
        line(46,y,row,11.5,gray)
        y-=17
    y-=8

def head(s):
    global y
    y-=10
    line(46,y,s,15,teal,True)
    y-=23

def table(rows,offsets):
    global y
    for i,row in enumerate(rows):
        c.setFillColor(ink if not i else "#EDF5F5" if i%2 else "#F7FAFC")
        c.rect(46,y-8,503,25,fill=1,stroke=0)
        for x,s in zip(offsets,row,strict=True):
            line(57+x,y,s,10.5,"white" if not i else ink,i==0)
        y-=25
    y-=10

def end():
    assert y>54,y
    c.showPage()

page(1,"Data preprocessing","Source   /   Kaggle, alanvourch/tmdb-movies-daily-updates     •     build.py     •     reports/preprocessing.json")
para("Reelwise builds its catalog from a TMDb snapshot dated 15 December 2026. The source contains 1,287,536 rows across 30 columns. The cleaning process retains 100,000 films for indexing.")
head("Which films qualify?")
table([("Cumulative selection rule","Rows remaining"),("Original CSV","1,287,536"),("Nonempty title","1,287,519"),("Nonempty overview","1,088,363"),("Valid poster path","851,113"),("Valid release date","803,129"),("Released by the snapshot date","801,392"),("At least 10 TMDb votes","103,130"),("Unique, positive TMDb ID","103,130"),("Top films by vote count","100,000")],[0,366])
para("The vote threshold removes 698,262 rows, the largest reduction. The final cut orders films by descending vote count, breaking ties by ascending TMDb ID. This favors widely rated films and can leave newer or lesser-known titles out of the catalog.")
head("How the records are standardized")
para("Each TMDb ID becomes the movie key. The release date supplies the year and decade. Cast and director names become separate entries so a search can match any credited person. Genre labels use a consistent vocabulary, including Sci-Fi for Science Fiction.")
para("TMDb vote_average supplies the rating and vote_count supplies the vote total. IMDb fields remain separate. Missing credits and keywords stay empty. A runtime of zero means unknown and cannot satisfy a duration filter.")
end()
page(2,"Hybrid candidate retrieval","Implementation   /   build.py and engine.py     •     Index measurements from reports/index.json")
para("The same film profile supports two kinds of search. BM25 rewards matching words, while the BGE encoder finds related meanings even when the wording differs.")
head("Building the indexes")
para("Each profile includes the title, year, genres, keywords, director, first 15 cast members, full overview, language and country. The full cast remains available for actor filters. Both indexes follow the same movie ID order so their results refer to the same films.")
table([("Index","Representation","Scoring method"),("BM25","287,733 distinct terms","Term frequency and rarity"),("FAISS IndexFlatIP","100,000 vectors of 768 values","Cosine similarity")],[0,124,304])
para("BM25 discounts repeated terms and adjusts for profile length with k1 = 1.5 and b = 0.75. BAAI/bge-base-en-v1.5 encodes up to 512 tokens per profile. Normalizing each vector to unit length makes its inner product with a normalized query equal to cosine similarity.")
head("Combining relevance and film quality")
para("A third signal estimates quality. It combines a vote-adjusted rating (80%), log-scaled vote count (15%) and popularity (5%). Ratings with few votes move closer to the catalog mean. The 75th percentile of vote counts sets the strength of that adjustment.")
para("Each signal ranks the candidates independently. A film earns weight / (60 + rank) from each list. The model adds these contributions, giving tied scores the same rank.")
table([("Query type","BM25","BGE","Quality"),("General search","43%","42%","15%"),("Metadata only","22%","23%","55%")],[0,205,300,393])
para("For a plot description, words and meaning carry most of the weight. When the request supplies only factual filters, such as a year and genre, quality has more influence among the films that qualify.")
end()
page(3,"Filtering and final ranking","Implementation   /   intent.py and engine.py     •     reports/query-verification.json and reports/metrics.json")
para('Consider the request "Show me films starring Tom Holland, excluding Spider-Man films." The model must identify the actor, keep the exclusion in force and order the remaining films.')
head("1   Interpret the request")
para("Compact mode reads explicit names and filters directly. Qwen 3 8B can parse more complex requests into structured fields. Explicit constraints take priority. Inferred themes guide relevance without automatically excluding films.")
para("The actor check searches the full cast. Exclusions scan titles, credits, genres, keywords and overviews, including franchise aliases such as Peter Parker. The example leaves 40 exact matches. If a requested person is absent, the system flags the missing match.")
head("2   Choose a diverse shortlist")
para("The model considers exact matches first. If necessary, it fills gaps with films that miss the fewest positive constraints. Exclusions always apply. From up to 100 retrieved films, it retains up to 25 candidates with distinct titles.")
para("After the first three selections, the model subtracts 6% of the maximum cosine similarity to an already selected film from 94% of the relevance score. This reduces repetition while keeping relevance dominant.")
head("3   Rerank the selected films")
para("Qwen scores up to 12 candidates in one JSON response. Each candidate includes a rating, credits, genres, keywords and up to 120 characters of overview. Only this prompt uses the shortened overview. Invalid, incomplete or identical scores leave the Hybrid order intact.")
para("The model rescales each signal to the 0 to 1 range and sorts the selected ten by 0.80 × Hybrid + 0.20 × Qwen. This can move a stronger match up without replacing a film in the selected set.")
table([("Held-out set, 40 prompts","Precision@10","NDCG@10"),("Hybrid","0.9825","0.8657"),("Hybrid with Qwen","0.9825","0.8740")],[0,212,362])
para("Precision measures the share of relevant films in the first ten. NDCG gives more credit for placing highly graded films near the top. Grades use TMDb ratings and metadata, so the gain measures agreement with those labels.")
end()
c.save()
assert len(PdfReader(path).pages)==3
