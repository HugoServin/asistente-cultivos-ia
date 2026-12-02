from pathlib import Path
import json, platform, unicodedata
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import sklearn, nltk
from nltk.tokenize import RegexpTokenizer
from nltk.stem.snowball import SnowballStemmer
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.metrics import classification_report, accuracy_score, precision_recall_fscore_support, ConfusionMatrixDisplay

# Lista explícita reducida y reproducible. Conserva negaciones (no, sin),
# verbos de acción, nombres de campos y unidades. No necesita descarga de corpus.
STOPWORDS=set('a al de del el la los las un una unos unas y o que qué en por para con mi mis me te se su sus es esta este estas estos lo le les aquí ahora favor por favor'.split())
tokenizador=RegexpTokenizer(r'\w+')
stemmer=SnowballStemmer('spanish')

def etapas(texto):
    normalizado=unicodedata.normalize('NFC',str(texto)).lower().strip()
    tokens=tokenizador.tokenize(normalizado)
    filtrados=[t for t in tokens if t not in STOPWORDS]
    raices=[stemmer.stem(t) for t in filtrados]
    return dict(original=texto,normalizado=normalizado,tokens=tokens,
                sin_stopwords=filtrados,stemming=raices)

def preprocesar(texto):
    return ' '.join(etapas(texto)['stemming'])

def metricas(y,p):
    precision,recall,f1,_=precision_recall_fscore_support(y,p,average='macro',zero_division=0)
    return dict(accuracy=accuracy_score(y,p),precision_macro=precision,recall_macro=recall,f1_macro=f1)

