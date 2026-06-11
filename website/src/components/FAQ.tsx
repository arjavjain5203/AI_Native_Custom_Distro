import React from 'react';
import styles from '../styles/FAQ.module.css';

const faqs = [
  {
    question: 'Does this require an internet connection?',
    answer: 'Most core features (planning, coding, local git) do not require an internet connection as models run locally. You only need internet for external tasks like pushing to GitHub or installing new packages.'
  },
  {
    question: 'Which LLMs does it use?',
    answer: 'By default, it uses a combination of Phi-3 Mini, Gemma 2B, and Qwen 2.5 Coder. The system is hardware-aware and will recommend or select models based on your available RAM and CPU/GPU.'
  },
  {
    question: 'Is my code safe?',
    answer: 'Yes. Since all model inference happens locally via Ollama, your source code and credentials never leave your machine. This is a primary design goal of the project.'
  },
  {
    question: 'Can I use it on other Linux distributions?',
    answer: 'While the project includes a custom Arch-based ISO for a seamless experience, the AI daemon and terminal client are Python-based and can be installed on most modern Linux distributions.'
  },
  {
    question: 'How does rollback work?',
    answer: 'Before any file modification, the Rollback Manager snapshots the current state. If a task fails or you’re unhappy with the results, you can issue a rollback command to restore files to their previous state.'
  }
];

const FAQ: React.FC = () => {
  return (
    <section id="faq" className={styles.faq}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <h2 className={styles.title}>Frequently Asked Questions</h2>
        </div>
        <div className={styles.list}>
          {faqs.map((faq, index) => (
            <div key={index} className={styles.item}>
              <h3 className={styles.question}>{faq.question}</h3>
              <p className={styles.answer}>{faq.answer}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default FAQ;
