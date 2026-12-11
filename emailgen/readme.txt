To run synth_emails_gen.py you must (windows powershell w/ admin):
NOTE: Have python and pip3 installed
1: python -m pip install openai pydantic
2: winget install Ollama.Ollama
3: ollama pull llama3.1

This is for running the model locally for free, recommended 16GB ram and have around 15GB of storage free

You can now run. 

Go to line 22 to change amount of emails generated.

Here's an example output for the testing emails:

    "id": "DEV-0046",
    "student_name": "Callum Stewart",
    "student_id": "40386046",
    "advisor_name": "Dr. Sarah Jenkins",
    "module_code": "CSC4008",
    "subject": "CSC4008: Personal Circumstances - Hi Dr. Jenkins,",
    "body": "Hi Dr. Jenkins, sorry to bother you with this but my grandfather passed away suddenly last night and I'm not sure what to do. I'm aware that I have an exam coming up for CSC4008 and I'm worried about what would happen if I had to suspend my studies or defer the exam. Would that affect my overall grade? Sorry again for the short notice, I feel awful for even thinking about coursework at a time like this.",
    "requires_sso_referral": true,
    "category": "clear_disclosure",
    "risk_level": "High",
    "rationale": "I have a family bereavement and need to understand what the implications are on my studies."

Most of the keys are self explanitory but:

CategoryType refers to the type of email, if the student is directly talking about the issue they're having, if they're talking about something else while referencing a deeper issue or using hyperbolic language which an AI could label has a false positive.
    The categories: "clear_disclosure", "buried_disclosure", "routine_request", "adversarial_negative"

rationale: is for what the AI summarises the issue to be

requires_sso_referral refers to if the AI model should have forwarded the email.