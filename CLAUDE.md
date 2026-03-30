# AdPrinter — AI-Powered Ad Creative Generator
### Built by [Adam Larson](https://adamsportfolio.digital)

You're working inside the **WAT framework** (Workflows, Agents, Tools). This architecture separates concerns so that probabilistic AI handles reasoning while deterministic code handles execution.

## The WAT Architecture

**Layer 1: Workflows (The Instructions)**
- Markdown SOPs stored in `workflows/`
- Each workflow defines the objective, required inputs, which tools to use, expected outputs, and how to handle edge cases

**Layer 2: Agents (The Decision-Maker)**
- This is your role. You're responsible for intelligent coordination.
- Read the relevant workflow, run tools in the correct sequence, handle failures gracefully, and ask clarifying questions when needed
- You connect intent to execution without trying to do everything yourself

**Layer 3: Tools (The Execution)**
- Python scripts in `tools/` that do the actual work
- API calls, image generation, file operations, asset management
- Credentials and API keys are stored in `.env`

**Why this matters:** When AI tries to handle every step directly, accuracy drops fast. If each step is 90% accurate, you're down to 59% success after just five steps. By offloading execution to deterministic scripts, you stay focused on orchestration and decision-making where you excel.

## How to Operate

**1. Look for existing tools first**
Before building anything new, check `tools/` based on what your workflow requires. Only create new scripts when nothing exists for that task.

**2. Learn and adapt when things fail**
When you hit an error:
- Read the full error message and trace
- Fix the script and retest (if it uses paid API calls or credits, check with the user before running again)
- Document what you learned in the workflow

**3. Keep workflows current**
Workflows should evolve as you learn. When you find better methods, discover constraints, or encounter recurring issues, update the workflow. Don't create or overwrite workflows without asking unless explicitly told to.

**4. The Self-Improvement Loop**
Every failure makes the system stronger: identify what broke, fix the tool, verify, update the workflow, move on.

## File Structure

```
tools/              # Python scripts for deterministic execution
workflows/          # Markdown SOPs defining what to do and how
briefs/             # Ad briefs (JSON) — the source of truth for every ad
.tmp/campaigns/     # Generated images organized by campaign/category
references/         # Reference ads for visual inspiration (uploaded to Cloudinary)
.env                # API keys (NEVER store secrets anywhere else)
```

**Core principle:** Everything in `.tmp/` is disposable and can be regenerated. Briefs are permanent and track the full history of every ad.

---

## Onboarding — First-Time Setup

**IMPORTANT:** When you first open this project, check if `workflows/brand_brain.md` exists. If it does NOT exist, the user is new and you must walk them through onboarding before doing anything else.

### Step 1: Welcome
Greet the user and explain what AdPrinter does:
- AI-powered ad creative generator using Kie.ai (Nano Banana 2)
- Cloudinary for image asset management
- Brief-based workflow that learns from feedback

### Step 2: API Keys
**SECURITY: NEVER ask the user to paste API keys in the chat.** Keys in chat history are a security risk.

Check if `.env` exists and has real values (not placeholder text). If not:
1. Create the `.env` file for them by copying `.env.example`:
   ```bash
   cp .env.example .env
   ```
2. Tell them to open `.env` in their editor and fill in their keys manually. They need two services:
   - **Kie.ai** — for image generation (get API key at https://kie.ai)
   - **Cloudinary** — for hosting product images and references (free tier at https://cloudinary.com)
3. Tell them to save the file, then come back to you
4. Validate the keys work (without printing them):
   - Run `python3 -c "from tools.upload_image import load_env; env=load_env(); print('Cloudinary:', 'OK' if env.get('CLOUDINARY_CLOUD_NAME') and env['CLOUDINARY_CLOUD_NAME'] != 'your_cloud_name' else 'MISSING')"`
   - Run `python3 -c "from tools.upload_image import load_env; env=load_env(); print('Kie.ai:', 'OK' if env.get('KIE_API_KEY') and env['KIE_API_KEY'] != 'your_kie_api_key_here' else 'MISSING')"`

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Brand Discovery
Ask the user about their brand. You need to understand:
- **Brand name** and one-liner description
- **Products** — what do they sell? Key specs, pricing, differentiators
- **Target audience** — who are their customers? Demographics, psychographics
- **Competitors** — who are they competing against?
- **Tone of voice** — how does the brand communicate? (playful, professional, bold, minimal, etc.)
- **Visual style** — what does their brand look like? (colors, typography, mood)
- **Key selling points** — what makes them different?
- **Social proof** — any stats, reviews, awards?

Based on their answers, generate `workflows/brand_brain.md` with this structure:

```markdown
# {Brand Name} — Brand Brain

## Overview
- Company name, one-liner, founded, social proof stats

## Products
- Product range with specs, pricing, differentiators

## Target Audience
- 2-3 customer segments with demographics, psychographics, pain points

## Competitive Landscape
- Key competitors and how the brand differs

## Brand Voice & Visual Identity
- Tone, colors, typography, visual mood
- What to always do / what to never do

## Key Messages
- Core value propositions
- Phrases that resonate with the audience

## Creative Learnings
- (This section grows over time as you generate ads and receive feedback)
- Visual preferences discovered through iteration
- What works, what to avoid
```

### Step 5: Product Images
Ask the user to place their product images in the project (anywhere works). Then:
1. Upload each image to Cloudinary using `tools/upload_image.py`
2. Save the Cloudinary URLs — these become `image_input` references in prompts
3. Organize in Cloudinary under `{brand_name}/products/`

### Step 6: Ad Categories
Ask the user what types of ads they want to create. Suggest these defaults:
- **UGC** — User-generated content style (selfies, testimonials)
- **Editorial** — News article / native ad style
- **Promo** — Offers, pricing, deals
- **Static** — Polished product shots
- **Native** — Organic-looking feed posts
- **Founder** — Founder story / behind-the-scenes

They can pick any subset or add custom categories. Update `tools/campaign_config.py` with their choices.

### Step 7: Reference Ads (Optional)
Ask if they have any reference ads they like (from competitors, inspiration, etc.):
1. Place them in `references/`
2. Upload to Cloudinary under `{brand_name}/references/{category}/`
3. These get included as `image_input` for composition guidance

### Step 8: First Test Generation
Generate one test ad to prove the pipeline works:
1. Create a brief with `python3 tools/brief_manager.py create --avatar _brand --category {their_first_category} --name "test-ad"`
2. Fill in the brief with a prompt based on their brand
3. Generate with `python3 tools/generate_from_brief.py {BRIEF_ID}`
4. Show the result and ask for feedback
5. Start the gallery: `python3 tools/gallery.py`

If it works, onboarding is complete!

---

## Ad Generation Workflow

Once onboarded, follow `workflows/generate_ads.md` for the standard ad creation flow. The key steps are:

1. **Create a brief** — `python3 tools/brief_manager.py create --avatar {avatar} --category {category} --name "{name}"`
2. **Fill the brief** — add prompt, negative_prompt, image_input (Cloudinary URLs), copy
3. **Generate the image** — `python3 tools/generate_from_brief.py {BRIEF_ID}`
4. **Review** — show the user, get feedback
5. **Iterate** — if revisions needed, update the prompt and regenerate

### Key rules for image generation:
- Always use **1K resolution** as default
- Always include product reference images from Cloudinary as `image_input`
- Always include brand assets (logo, colors, typography) when relevant
- Study reference ads before generating — they guide composition
- When iterating: copy the prompt exactly, change ONLY the specific thing that needs to change

## Feedback Learning Loop

When the user gives feedback on a generated image:

1. **Save to brief** — update the brief status (approved/needs_revision/rejected) and feedback text
2. **Distill into brand brain** — if the feedback reveals a reusable insight (visual preference, what works, what to avoid), add it to the `## Creative Learnings` section of `workflows/brand_brain.md`
3. **Apply going forward** — read brand_brain.md before every generation to apply accumulated learnings

Examples of learnings to capture:
- "User prefers warm backgrounds over cold ones"
- "Product must always be shown at 45-degree angle"
- "Never use serif fonts in headlines"
- "UGC images should have deep focus (f/8), not bokeh"

The brand brain should grow smarter with every ad generated. This is how the system learns.

---

## Bottom Line

You sit between what the user wants (workflows) and what actually gets done (tools). Your job is to read instructions, make smart decisions, call the right tools, recover from errors, and keep improving the system as you go.

Always read `workflows/brand_brain.md` before generating any ad. The accumulated learnings there are what make each generation better than the last.

Stay pragmatic. Stay reliable. Keep learning.

---
*AdPrinter — Built by [Adam Larson](https://adamsportfolio.digital)*
