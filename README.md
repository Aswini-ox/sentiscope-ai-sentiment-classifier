# 🧠 SentiScope AI – Sentiment Classification Platform

**Turning text into insights with AI-powered sentiment classification.**

SentiScope AI is a machine learning-based sentiment analysis platform that classifies text reviews into three categories: **Positive, Negative, and Neutral**. It uses TF-IDF feature extraction and a Support Vector Machine (SVM) classifier to understand text and predict its sentiment.

Developed as part of the **TEN (The Entrepreneurship Network) Artificial Intelligence Internship – Day 3, Task 2**.

---

## 🚀 Project Overview

Understanding customer opinions is important for businesses, product developers, and service providers. SentiScope AI helps analyze textual feedback automatically using machine learning.

Users can enter text reviews and receive sentiment predictions through an easy-to-use interface.

## ✨ Features

- 📝 Text Sentiment Analysis
- 🤖 Machine Learning-based Classification
- 📊 Positive, Negative and Neutral Predictions
- 🔍 TF-IDF Text Feature Extraction
- ⚙️ Support Vector Machine (LinearSVC)
- 📈 Sentiment Analytics Dashboard
- 📂 Bulk Review Analysis (if implemented)
- 📋 Analysis History (if implemented)
- 🎨 Modern, Responsive Light-Themed UI

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming |
| Pandas | Dataset handling |
| Scikit-learn | Machine learning |
| TF-IDF | Text feature extraction |
| LinearSVC | Sentiment classification |
| React / Streamlit | Frontend (depending on implementation) |
| FastAPI | Backend API (if implemented) |
| SQLite | Database (if implemented) |

## 🧠 Machine Learning Workflow

1. **Input Text:** User enters a review or feedback.
2. **Text Preprocessing:** Clean and prepare the text.
3. **Feature Extraction:** Convert text into numerical features using TF-IDF.
4. **Model Training:** Train a Linear Support Vector Classifier.
5. **Prediction:** Classify the input into Positive, Negative or Neutral.
6. **Output:** Display the predicted sentiment.

## 🏗️ System Architecture

```text
       User Input
           |
           v
    Text Preprocessing
           |
           v
    TF-IDF Vectorizer
           |
           v
     SVM Classifier
           |
           v
   Sentiment Prediction
           |
           v
     Dashboard Output
```

## 📂 Project Structure

```text
sentiscope-ai-sentiment-classifier/
│
├── frontend/              # Frontend application (if applicable)
├── backend/               # Backend API (if applicable)
├── dataset/               # Sentiment dataset
├── screenshots/           # Application screenshots
│
├── app.py                 # Application entry point (if applicable)
├── train.py               # Model training script (if applicable)
├── requirements.txt       # Python dependencies
├── README.md              # Project documentation
├── .gitignore             # Git ignored files
└── .env.example           # Environment variable template
```

*Adjust the folder structure to match the actual files in your repository.*

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Aswini-ox/sentiscope-ai-sentiment-classifier.git
```

### 2. Navigate to the Project

```bash
cd sentiscope-ai-sentiment-classifier
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Train the Model

If your project includes `train.py`:

```bash
python train.py
```

### 6. Run the Application

For a Streamlit application:

```bash
streamlit run app.py
```

For a FastAPI backend, if implemented:

```bash
uvicorn main:app --reload
```

Follow the actual frontend setup instructions if your project uses React.

## 📊 Model Evaluation

The model can be evaluated using:

- Accuracy
- Precision
- Recall
- F1-score
- Confusion Matrix

Actual evaluation results should be added after running the model on the test dataset.

```

## 🔮 Future Enhancements

- Multilingual sentiment classification
- Advanced deep learning models
- Real-time sentiment analytics
- Customer feedback insights
- Exportable analysis reports
- Improved model performance with larger datasets

## 🎯 Internship Information

| Detail | Information |
|---|---|
| Organization | The Entrepreneurship Network (TEN) |
| Domain | Artificial Intelligence |
| Task | Day 3 – Task 2 |
| Project | SentiScope AI |
| Student | Aswini R I |
| Employee ID | TEN/AI/17271616 |

## 👩‍💻 Author

**Aswini R I**

GitHub: [@Aswini-ox](https://github.com/Aswini-ox)

LinkedIn: [Aswini R I](https://linkedin.com/in/aswiniswinistephen0928)

---

⭐ If you find this project interesting, consider giving the repository a star!

**Built with Python, Machine Learning and AI.**
