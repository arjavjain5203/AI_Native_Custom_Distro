import React from 'react';
import styles from '../styles/UseCases.module.css';

const examples = [
  {
    category: 'Project Creation',
    command: 'ai-os "create a fastapi project with a health endpoint"',
    result: 'Generates directory structure, main.py, requirements.txt, and initializes git.'
  },
  {
    category: 'Git Workflow',
    command: 'ai-os "initialize git, create a .gitignore, and make the first commit"',
    result: 'Handles all git overhead in a single logical operation.'
  },
  {
    category: 'GitHub Integration',
    command: 'ai-os "create a github repo and push the project"',
    result: 'Interacts with GitHub API and git tools to publish your work.'
  },
  {
    category: 'Code Analysis',
    command: 'ai-os "explain what the main.py file does"',
    result: 'Analysis Agent parses code and provides a natural language summary.'
  },
  {
    category: 'Code Modification',
    command: 'ai-os "add input validation to the user registration endpoint"',
    result: 'Coding Agent retrieves context, applies edits, and verifies the change.'
  },
  {
    category: 'System Tasks',
    command: 'ai-os "install and verify developer tooling"',
    result: 'System tools manage package installation and environment checks.'
  }
];

const UseCases: React.FC = () => {
  return (
    <section id="use-cases" className={styles.useCases}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <h2 className={styles.title}>Natural Language Workflows</h2>
          <p className={styles.subtitle}>Stop fighting your tools. Just tell the system what you want to achieve.</p>
        </div>
        <div className={styles.grid}>
          {examples.map((example, index) => (
            <div key={index} className={styles.card}>
              <div className={styles.category}>{example.category}</div>
              <div className={styles.command}>
                <span className={styles.prompt}>$</span> {example.command}
              </div>
              <p className={styles.result}>{example.result}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default UseCases;
