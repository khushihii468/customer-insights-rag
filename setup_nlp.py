"""Download optional NLP resources after installing requirements.txt."""
import subprocess
import sys

if __name__ == '__main__':
    import nltk
    subprocess.check_call([sys.executable, '-m', 'spacy', 'download', 'en_core_web_sm'])
    for resource in ['punkt','punkt_tab','stopwords','wordnet','averaged_perceptron_tagger',
                     'averaged_perceptron_tagger_eng','maxent_ne_chunker','maxent_ne_chunker_tab','words']:
        nltk.download(resource, quiet=True)
    print('NLP setup finished. Run build.py next.')
