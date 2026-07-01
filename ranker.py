import os
import json
import datetime
import argparse
import csv

# List of consulting/services companies to avoid
CONSULTING_COMPANIES = {
    "tcs", "infosys", "wipro", "accenture", "cognizant", "capgemini",
    "tech mahindra", "hcl", "l&t", "ltimindtree", "mindtree", 
    "tata consultancy services", "tata consultancy", "infosys limited",
    "wipro technologies", "cognizant technology solutions"
}

def parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.datetime.strptime(date_str.strip(), "%Y-%m-%d")
    except:
        return None

def is_honeypot(candidate, reference_date):
    # Rule 1: Expert skill with 0 duration
    expert_zero_count = sum(1 for s in candidate.get("skills", []) 
                            if s.get("proficiency") == "expert" and s.get("duration_months", 0) == 0)
    if expert_zero_count >= 1:
        return True, f"Expert skill with 0 months duration (Count: {expert_zero_count})"

    # Rule 2 & 3: Career history anomalies
    yoe = candidate["profile"].get("years_of_experience", 0)
    for job in candidate.get("career_history", []):
        start_s = job.get("start_date")
        end_s = job.get("end_date")
        duration = job.get("duration_months", 0)
        dur_y = duration / 12.0

        # Job duration exceeds profile YoE
        if dur_y > yoe + 0.5 and yoe > 0:
            return True, f"Single job duration ({dur_y:.1f}y) exceeds total profile YoE ({yoe:.1f}y)"

        # Job duration exceeds actual calendar time
        if start_s:
            start_d = parse_date(start_s)
            if start_d:
                end_d = parse_date(end_s) if end_s else reference_date
                if end_d:
                    calendar_months = (end_d.year - start_d.year) * 12 + (end_d.month - start_d.month) + 1
                    if duration > calendar_months + 6:
                        return True, f"Job duration ({duration}m) exceeds calendar elapsed months ({calendar_months}m) from {start_s} to {end_s or 'present'}"

    return False, ""

def score_candidate(candidate, weights, reference_date):
    # Default weights if not custom
    w_role = weights.get("role", 30)
    w_skills = weights.get("skills", 35)
    w_experience = weights.get("experience", 15)
    w_company_type = weights.get("company_type", 10)
    w_behavior = weights.get("behavior", 10)

    # Honeypot Check
    honeypot, reason = is_honeypot(candidate, reference_date)
    if honeypot:
        return -9999.0, {
            "total_score": -9999.0,
            "honeypot": True,
            "honeypot_reason": reason,
            "role_score": 0.0,
            "skills_score": 0.0,
            "exp_score": 0.0,
            "company_score": 0.0,
            "behavior_score": 0.0,
            "reasoning": f"Disqualified: Invalid candidate profile data ({reason})."
        }

    profile = candidate.get("profile", {})
    headline = profile.get("headline", "").lower()
    summary = profile.get("summary", "").lower()
    current_title = profile.get("current_title", "").lower()
    yoe = profile.get("years_of_experience", 0.0)

    # 1. Role Score (Max 100% of w_role)
    role_score = 0.0
    title_matches = ["ai engineer", "ml engineer", "machine learning", "nlp", "natural language", "search engineer", "information retrieval", "retrieval", "recommendation", "deep learning", "data scientist"]
    disqualifying_titles = ["marketing", "operations manager", "accountant", "civil", "mechanical", "support", "sales", "hr manager", "human resources", "recruiter", "finance", "business analyst"]

    # Check if current title matches AI/ML
    has_target_title = any(kw in current_title for kw in title_matches)
    has_target_headline = any(kw in headline for kw in title_matches)
    
    if has_target_title:
        role_score += 70.0
    elif has_target_headline:
        role_score += 40.0
    else:
        # Check summary/career history for AI titles
        has_past_title = any(any(kw in j.get("title", "").lower() for kw in title_matches) for j in candidate.get("career_history", []))
        if has_past_title:
            role_score += 20.0

    # Apply disqualification/down-weight for irrelevant current roles
    is_irrelevant = any(kw in current_title for kw in disqualifying_titles)
    if is_irrelevant:
        role_score -= 50.0

    # Ensure role score is between 0 and 100
    role_score = max(0.0, min(100.0, role_score))

    # 2. Experience Score (Max 100% of w_experience)
    exp_score = 0.0
    # Sweet spot is 5-9 years
    if 5.0 <= yoe <= 9.0:
        exp_score = 100.0
    elif 4.0 <= yoe < 5.0:
        exp_score = 80.0
    elif 9.0 < yoe <= 12.0:
        exp_score = 80.0
    elif yoe < 4.0:
        # Junior penalty
        exp_score = max(20.0, yoe * 15.0)
    else:
        # Senior architect
        exp_score = max(40.0, 100.0 - (yoe - 12.0) * 5.0)

    # 3. Skills Score (Max 100% of w_skills)
    skills_score = 0.0
    candidate_skills = {s.get("name", "").lower(): s for s in candidate.get("skills", [])}
    
    # Core Skills (vector search, embeddings, evaluation, strong python)
    core_search = ["pinecone", "weaviate", "qdrant", "milvus", "opensearch", "elasticsearch", "faiss"]
    core_embeddings = ["embeddings", "sentence-transformers", "transformers", "huggingface", "nlp", "bert", "roberta", "deep learning"]
    core_eval = ["ndcg", "mrr", "map", "a/b testing", "evaluation", "frameworks", "offline-to-online", "offline to online"]
    
    found_search = sum(1 for s in core_search if s in candidate_skills)
    found_embeddings = sum(1 for s in core_embeddings if s in candidate_skills)
    found_eval = sum(1 for s in core_eval if s in candidate_skills)
    
    skills_score += min(3.0, found_search) * 10.0
    skills_score += min(3.0, found_embeddings) * 10.0
    skills_score += min(3.0, found_eval) * 10.0
    
    if "python" in candidate_skills:
        skills_score += 10.0
        
    # Secondary skills (LoRA, QLoRA, LTR, XGBoost, PyTorch)
    secondary_skills = ["lora", "qlora", "peft", "fine-tuning", "fine tuning", "learning-to-rank", "learning to rank", "ltr", "xgboost", "pytorch"]
    found_secondary = sum(1 for s in secondary_skills if s in candidate_skills)
    skills_score += found_secondary * 5.0

    # LangChain / OpenAI Trap Check:
    has_trap_skills = any(k in candidate_skills for k in ["langchain", "llamaindex", "openai", "chatgpt"])
    if has_trap_skills and (found_search == 0 and found_embeddings == 0):
        skills_score -= 20.0
        
    # Keyword stuffer penalty (listing too many skills: > 15)
    if len(candidate_skills) > 15:
        skills_score -= 10.0

    skills_score = max(0.0, min(100.0, skills_score))

    # 4. Company Type & Tenure Score (Max 100% of w_company_type)
    company_score = 100.0
    
    # Check if all companies in history are consulting/services
    history = candidate.get("career_history", [])
    if history:
        all_consulting = True
        total_tenure = 0
        job_count = len(history)
        
        for job in history:
            comp_name = job.get("company", "").lower()
            is_consulting = any(c in comp_name for c in CONSULTING_COMPANIES)
            if not is_consulting:
                all_consulting = False
            total_tenure += job.get("duration_months", 0)
            
        if all_consulting:
            company_score -= 60.0  # Heavy penalty for pure consulting history
            
        # Title Chaser Check (switching jobs every <1.5 years)
        if job_count >= 2:
            avg_tenure = total_tenure / job_count
            if avg_tenure < 18.0:
                company_score -= 20.0
    else:
        company_score = 50.0  # No career history

    company_score = max(0.0, min(100.0, company_score))

    # 5. Behavioral Score (Max 100% of w_behavior)
    behavior_score = 50.0 # start at base
    signals = candidate.get("redrob_signals", {})
    
    # Notice Period
    notice = signals.get("notice_period_days", 90)
    if notice <= 30:
        behavior_score += 15.0
    elif notice <= 60:
        behavior_score += 5.0
    else:
        behavior_score -= 10.0
        
    # Last Active Date
    last_active = parse_date(signals.get("last_active_date"))
    if last_active:
        days_inactive = (reference_date - last_active).days
        if days_inactive <= 30:
            behavior_score += 15.0
        elif days_inactive <= 90:
            behavior_score += 5.0
        elif days_inactive > 180:
            behavior_score -= 30.0  # Unavailability penalty
            
    # Recruiter Response Rate
    resp_rate = signals.get("recruiter_response_rate", 0.5)
    if resp_rate >= 0.70:
        behavior_score += 15.0
    elif resp_rate < 0.20:
        behavior_score -= 30.0  # Unavailability penalty
        
    # GitHub Activity
    git_score = signals.get("github_activity_score", -1)
    if git_score >= 70:
        behavior_score += 10.0
    elif git_score >= 40:
        behavior_score += 5.0
    elif git_score == -1:
        behavior_score -= 5.0

    # Willing to relocate / Location
    relocate = signals.get("willing_to_relocate", True)
    location_str = profile.get("location", "").lower() + " " + profile.get("country", "").lower()
    is_target_location = any(loc in location_str for loc in ["pune", "noida", "hyderabad", "mumbai", "delhi", "ncr", "india"])
    
    if not is_target_location and not relocate:
        behavior_score -= 30.0  # Location mismatch penalty

    behavior_score = max(0.0, min(100.0, behavior_score))

    # Weighted Sum
    total_score = (
        (role_score * w_role) +
        (skills_score * w_skills) +
        (exp_score * w_experience) +
        (company_score * w_company_type) +
        (behavior_score * w_behavior)
    ) / 100.0

    # 6. Generate Reasoning
    matching_skills = [s.get("name") for s in candidate.get("skills", []) 
                       if s.get("name", "").lower() in (core_search + core_embeddings + core_eval + ["python"])][:3]
    skills_phrase = f"expert in {', '.join(matching_skills)}" if matching_skills else "strong ML fundamentals"
    
    active_phrase = "highly active on Redrob" if (last_active and (reference_date - last_active).days <= 60) else "passive candidate"
    notice_phrase = f"{notice}-day notice" if notice > 0 else "immediate joiner"
    
    company_type = "product company" if company_score >= 80 else "services/hybrid"
    
    reasoning = (
        f"Experienced AI/ML Engineer with {yoe:.1f} years of experience at a {company_type} ({profile.get('current_company')}). "
        f"Demonstrates matching search and retrieval capabilities ({skills_phrase}), is an {notice_phrase}, and is {active_phrase}."
    )

    return total_score, {
        "total_score": round(total_score, 2),
        "honeypot": False,
        "role_score": round(role_score, 2),
        "skills_score": round(skills_score, 2),
        "exp_score": round(exp_score, 2),
        "company_score": round(company_score, 2),
        "behavior_score": round(behavior_score, 2),
        "reasoning": reasoning
    }

def rank_candidates(candidates, weights=None, reference_date=None):
    if weights is None:
        weights = {}
    if reference_date is None:
        reference_date = datetime.datetime(2026, 6, 4) # ZIP reference date

    scored_list = []
    for c in candidates:
        score, details = score_candidate(c, weights, reference_date)
        scored_list.append((score, c["candidate_id"], c, details))

    scored_list.sort(key=lambda x: (-x[0], x[1]))

    ranked_results = []
    for i, (score, cid, candidate, details) in enumerate(scored_list):
        rank = i + 1
        ranked_results.append({
            "rank": rank,
            "candidate_id": cid,
            "score": details["total_score"],
            "reasoning": details["reasoning"],
            "details": details,
            "candidate": candidate
        })
    return ranked_results

def main():
    parser = argparse.ArgumentParser(description="Rank candidates for Redrob Challenge.")
    parser.add_argument("--candidates", required=True, help="Path to candidates.jsonl")
    parser.add_argument("--out", required=True, help="Output path for ranked CSV")
    args = parser.parse_args()

    candidates = []
    print(f"Loading candidates from {args.candidates}...")
    with open(args.candidates, "r", encoding="utf-8") as f:
        for line in f:
            candidates.append(json.loads(line))
    print(f"Loaded {len(candidates)} candidates.")

    print("Ranking candidates...")
    results = rank_candidates(candidates)

    top_100 = results[:100]
    print(f"Saving top 100 to {args.out}...")
    
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["candidate_id", "rank", "score", "reasoning"])
        for r in top_100:
            writer.writerow([r["candidate_id"], r["rank"], r["score"], r["reasoning"]])
            
    print("Ranking complete. CSV saved successfully.")

if __name__ == "__main__":
    main()
