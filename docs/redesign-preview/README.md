# Intvia redesign review

These screenshots show the local production build on `redesign/frontend`. Interview and report content is fictional. Browser requests for those screens were intercepted with fixtures.

| Screen | 1440 × 960 | 820 × 1180 | 390 × 844 |
| --- | --- | --- | --- |
| home | [desktop](desktop/home.jpg) | [tablet](tablet/home.jpg) | [mobile](mobile/home.jpg) |
| setup | [desktop](desktop/setup.jpg) | [tablet](tablet/setup.jpg) | [mobile](mobile/setup.jpg) |
| consent | [desktop](desktop/consent.jpg) | [tablet](tablet/consent.jpg) | [mobile](mobile/consent.jpg) |
| review | [desktop](desktop/review.jpg) | [tablet](tablet/review.jpg) | [mobile](mobile/review.jpg) |
| preparing | [desktop](desktop/preparing.jpg) | [tablet](tablet/preparing.jpg) | [mobile](mobile/preparing.jpg) |
| interview | [desktop](desktop/interview.jpg) | [tablet](tablet/interview.jpg) | [mobile](mobile/interview.jpg) |
| report | [desktop](desktop/report.jpg) | [tablet](tablet/report.jpg) | [mobile](mobile/report.jpg) |
| about | [desktop](desktop/about.jpg) | [tablet](tablet/about.jpg) | [mobile](mobile/about.jpg) |
| privacy | [desktop](desktop/privacy.jpg) | [tablet](tablet/privacy.jpg) | [mobile](mobile/privacy.jpg) |
| gallery | [desktop](desktop/gallery.jpg) | [tablet](tablet/gallery.jpg) | [mobile](mobile/gallery.jpg) |
| 404 | [desktop](desktop/404.jpg) | [tablet](tablet/404.jpg) | [mobile](mobile/404.jpg) |

## Preview locally

Use Node 24 or newer. From the repository root:

```powershell
cd frontend
npm ci
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```

Open http://127.0.0.1:4173. The homepage demo, sample report excerpt, and FAQs work locally without an API. Creating a real session requires a configured API. For an interactive look at report sections with fictional data, run `npm run dev` and open `/report/demo` on the printed development URL.

## Repeat browser checks

From `frontend`, build first. On Windows with Edge installed:

```powershell
$env:PW_CHANNEL = 'msedge'
npm run test:e2e
```

Other environments can install Chromium with `npx playwright install chromium` and run the suite with `PW_CHANNEL` unset. Tests launch the preview on port 4176. Set `INTVIA_SCREENSHOTS` to an absolute output directory to regenerate viewport captures.

## Artwork

The built-in image generator produced two original editorial images. The hero direction was a software engineer in headphones at a desk, photographed in profile with warm slatted light and dark negative space. The preparation image was an overhead notebook with a system sketch beside a keyboard in amber light. Optimized WebP files are in [frontend/public/images](../../frontend/public/images). The homepage selects a dedicated mobile crop and loads the notebook image lazily.
