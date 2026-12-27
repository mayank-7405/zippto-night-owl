# Zippto Night Owl: are late-night orders making money?

**Answer:** no. Contribution is -Rs 21.52 per night order (day: +Rs 97.17), and the free-delivery lift faded to zero by week 8.

- Report with 1-page CFO memo: [report/Zippto_Night_Owl_Report.pdf](report/Zippto_Night_Owl_Report.pdf)
- Live dashboard: ADD_STREAMLIT_LINK

## Run it
```
pip install -r requirements.txt
python run_queries.py   # cleans the data and answers the 12 questions
python analysis.py      # economics, experiment, novelty, bonus
python verify.py        # independent recomputation of the 12 answers
python report.py        # builds the PDF
streamlit run app.py
```

## Files
| File | What it does |
|---|---|
| sql/01_clean.sql | Cleaning and margin build-up |
| sql/02_questions.sql | The 12 queries |
| outputs/answer_table.csv | Answers with their queries |
| analysis.py | Unit economics, experiment, forecast |
| app.py | Streamlit dashboard |

AI use (Claude) is described in section 7 of the report.
