import os
import json
import datetime
from fastapi import FastAPI, HTTPException, Body
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import csv

# Import the ranker functions
from ranker import rank_candidates, is_honeypot, score_candidate

app = FastAPI(title="Redrob Recruiter Analytics Dashboard")

# Global data store
CANDIDATES = []
LATEST_RANKING = []
REFERENCE_DATE = datetime.datetime(2026, 6, 4)

# Path to the data files
CANDIDATES_PATH = "[PUB] India_runs_data_and_ai_challenge/India_runs_data_and_ai_challenge/candidates.jsonl"
SAMPLE_CANDIDATES_PATH = "[PUB] India_runs_data_and_ai_challenge/India_runs_data_and_ai_challenge/sample_candidates.json"

@app.on_event("startup")
def load_data():
    global CANDIDATES
    print("Loading candidate database...")
    # Check if main dataset exists
    if os.path.exists(CANDIDATES_PATH):
        try:
            with open(CANDIDATES_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        CANDIDATES.append(json.loads(line))
            print(f"Loaded {len(CANDIDATES)} candidates from candidates.jsonl")
            return
        except Exception as e:
            print(f"Error loading candidates.jsonl: {e}, falling back to sample")
            
    if os.path.exists(SAMPLE_CANDIDATES_PATH):
        try:
            with open(SAMPLE_CANDIDATES_PATH, "r", encoding="utf-8") as f:
                CANDIDATES = json.load(f)
            print(f"Loaded {len(CANDIDATES)} candidates from sample_candidates.json (fallback)")
        except Exception as e:
            print(f"Error loading sample: {e}")
            
    if not CANDIDATES:
        print("WARNING: No candidates could be loaded!")

# Serve static dashboard files
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)

@app.get("/")
def read_root():
    # Return index.html from static folder
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return HTMLResponse(content=open(index_path, "r", encoding="utf-8").read())
    return HTMLResponse("<h3>Dashboard frontend files not found in static/. Please wait while they are created.</h3>")

@app.get("/api/candidates")
def get_candidates(page: int = 1, limit: int = 20, search: str = "", honeypot_filter: str = "all"):
    # Filter candidates
    filtered = []
    search_lower = search.lower() if search else ""
    
    for c in CANDIDATES:
        cid = c["candidate_id"]
        name = c["profile"]["anonymized_name"].lower()
        title = c["profile"]["current_title"].lower()
        headline = c["profile"]["headline"].lower()
        summary = c["profile"]["summary"].lower()
        
        # Search criteria
        if search_lower:
            if (search_lower not in cid and 
                search_lower not in name and 
                search_lower not in title and 
                search_lower not in headline and
                search_lower not in summary):
                continue
                
        # Honeypot filter
        hp, hp_reason = is_honeypot(c, REFERENCE_DATE)
        if honeypot_filter == "honeypot" and not hp:
            continue
        elif honeypot_filter == "clean" and hp:
            continue
            
        filtered.append({
            "candidate_id": cid,
            "name": c["profile"]["anonymized_name"],
            "headline": c["profile"]["headline"],
            "current_title": c["profile"]["current_title"],
            "current_company": c["profile"]["current_company"],
            "years_of_experience": c["profile"]["years_of_experience"],
            "location": c["profile"]["location"],
            "country": c["profile"]["country"],
            "is_honeypot": hp,
            "honeypot_reason": hp_reason,
            "skills": [s["name"] for s in c.get("skills", [])[:5]]
        })
        
    # Paginate
    start = (page - 1) * limit
    end = start + limit
    paginated = filtered[start:end]
    
    return {
        "total": len(filtered),
        "page": page,
        "limit": limit,
        "candidates": paginated
    }

@app.get("/api/candidates/{candidate_id}")
def get_candidate_detail(candidate_id: str):
    for c in CANDIDATES:
        if c["candidate_id"] == candidate_id:
            hp, hp_reason = is_honeypot(c, REFERENCE_DATE)
            # Add honeypot status to details
            details = c.copy()
            details["is_honeypot"] = hp
            details["honeypot_reason"] = hp_reason
            return details
    raise HTTPException(status_code=404, detail="Candidate not found")

@app.post("/api/rank")
def run_ranking(weights: dict = Body(...)):
    global LATEST_RANKING
    try:
        print(f"Running ranking with weights: {weights}")
        ranked = rank_candidates(CANDIDATES, weights, REFERENCE_DATE)
        LATEST_RANKING = ranked
        
        # return top 100 for display
        display_results = []
        for r in ranked[:100]:
            c = r["candidate"]
            display_results.append({
                "rank": r["rank"],
                "candidate_id": r["candidate_id"],
                "name": c["profile"]["anonymized_name"],
                "current_title": c["profile"]["current_title"],
                "current_company": c["profile"]["current_company"],
                "score": r["score"],
                "reasoning": r["reasoning"],
                "is_honeypot": r["details"]["honeypot"],
                "honeypot_reason": r["details"].get("honeypot_reason", ""),
                "skills_score": r["details"]["skills_score"],
                "role_score": r["details"]["role_score"],
                "exp_score": r["details"]["exp_score"],
                "company_score": r["details"]["company_score"],
                "behavior_score": r["details"]["behavior_score"],
            })
        return {
            "success": True,
            "count": len(ranked),
            "top_100": display_results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ranking failed: {e}")

@app.get("/api/stats")
def get_dashboard_stats():
    # Computes aggregate statistics of candidate pool
    exp_distribution = {"0-2": 0, "3-5": 0, "6-8": 0, "9-12": 0, "13+": 0}
    notice_distribution = {"Immediate (<=30)": 0, "Standard (31-60)": 0, "Long (61+)": 0}
    mode_distribution = {}
    honeypot_count = 0
    total = len(CANDIDATES)
    
    for c in CANDIDATES:
        yoe = c["profile"].get("years_of_experience", 0)
        if yoe < 3.0:
            exp_distribution["0-2"] += 1
        elif yoe < 6.0:
            exp_distribution["3-5"] += 1
        elif yoe < 9.0:
            exp_distribution["6-8"] += 1
        elif yoe <= 12.0:
            exp_distribution["9-12"] += 1
        else:
            exp_distribution["13+"] += 1
            
        notice = c["redrob_signals"].get("notice_period_days", 90)
        if notice <= 30:
            notice_distribution["Immediate (<=30)"] += 1
        elif notice <= 60:
            notice_distribution["Standard (31-60)"] += 1
        else:
            notice_distribution["Long (61+)"] += 1
            
        mode = c["redrob_signals"].get("preferred_work_mode", "hybrid")
        mode_distribution[mode] = mode_distribution.get(mode, 0) + 1
        
        hp, _ = is_honeypot(c, REFERENCE_DATE)
        if hp:
            honeypot_count += 1
            
    return {
        "total_pool_size": total,
        "honeypot_count": honeypot_count,
        "clean_count": total - honeypot_count,
        "experience_stats": exp_distribution,
        "notice_period_stats": notice_distribution,
        "work_mode_stats": mode_distribution
    }

@app.post("/api/export")
def export_csv(participant_id: str = Body(..., embed=True)):
    global LATEST_RANKING
    if not LATEST_RANKING:
        # Default run ranking
        LATEST_RANKING = rank_candidates(CANDIDATES, {}, REFERENCE_DATE)
        
    filename = f"{participant_id.strip()}.csv"
    filepath = os.path.join(os.path.dirname(__file__), filename)
    
    try:
        # Write CSV
        with open(filepath, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["candidate_id", "rank", "score", "reasoning"])
            for r in LATEST_RANKING[:100]:
                writer.writerow([r["candidate_id"], r["rank"], r["score"], r["reasoning"]])
                
        # Validate CSV using validate_submission.py logic
        from validate_submission import validate_submission
        errors = validate_submission(filepath)
        
        if errors:
            return {
                "success": False,
                "filename": filename,
                "message": "CSV exported but failed validation.",
                "errors": errors
            }
            
        return {
            "success": True,
            "filename": filename,
            "message": "CSV exported and validated successfully! Conforms to rules.",
            "filepath": filepath
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export failed: {e}")

# Mount static directory to serve assets
app.mount("/static", StaticFiles(directory=static_dir), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8080)
