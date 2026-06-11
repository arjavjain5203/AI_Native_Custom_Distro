import React from 'react';
import { MessageSquare, GitBranch, Play, CheckCircle } from 'lucide-react';
import styles from '../styles/Workflow.module.css';

const steps = [
  {
    icon: <MessageSquare />,
    title: 'Natural Language Input',
    description: 'Enter your command in the AI terminal. The orchestrator classifies your intent and selects the best agent.'
  },
  {
    icon: <GitBranch />,
    title: 'Structured Planning',
    description: 'The Planner Agent decomposes your request into a series of logical steps, which are presented for your approval.'
  },
  {
    icon: <Play />,
    title: 'Mediated Execution',
    description: 'Approved steps are executed via the Tool Engine, with the system managing files, git, and system resources safely.'
  },
  {
    icon: <CheckCircle />,
    title: 'Verification & History',
    description: 'Results are verified, file changes are snapshotted for rollback, and the entire task is recorded in SQLite.'
  }
];

const Workflow: React.FC = () => {
  return (
    <section id="workflow" className={styles.workflow}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <h2 className={styles.title}>How It Works</h2>
          <p className={styles.subtitle}>A transparent, step-by-step orchestration process.</p>
        </div>
        <div className={styles.steps}>
          {steps.map((step, index) => (
            <div key={index} className={styles.step}>
              <div className={styles.iconWrapper}>
                {step.icon}
                {index < steps.length - 1 && <div className={styles.connector}></div>}
              </div>
              <div className={styles.content}>
                <h3 className={styles.stepTitle}>{step.title}</h3>
                <p className={styles.stepDescription}>{step.description}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Workflow;
