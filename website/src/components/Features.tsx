import React from 'react';
import { Shield, Cpu, Zap, Lock, RefreshCcw, Layout } from 'lucide-react';
import styles from '../styles/Features.module.css';

const features = [
  {
    icon: <Shield />,
    title: '100% Local & Private',
    description: 'All models run locally via Ollama. No data leaves your machine, ensuring complete privacy for your code and credentials.'
  },
  {
    icon: <Cpu />,
    title: 'Multi-Agent System',
    description: 'Specialized agents (Planner, Executor, Coding, Analysis) work together to decompose tasks and execute them safely.'
  },
  {
    icon: <Zap />,
    title: 'Safe Tool Engine',
    description: 'Granular permissions and explicit tool mediation ensure the AI only performs actions you’ve approved.'
  },
  {
    icon: <RefreshCcw />,
    title: 'Rollback Support',
    description: 'Built-in undo capability. Snapshotting files before modification allows you to revert changes from any completed task.'
  },
  {
    icon: <Lock />,
    title: 'Hardware-Aware',
    description: 'Automatically detects your system resources and selects the optimal models (Phi-3, Gemma, Qwen) for the best performance.'
  },
  {
    icon: <Layout />,
    title: 'Arch-Based ISO',
    description: 'Ships as a custom Arch Linux ISO build, providing a ready-to-use, optimized developer environment out of the box.'
  }
];

const Features: React.FC = () => {
  return (
    <section id="features" className={styles.features}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <h2 className={styles.title}>Core Capabilities</h2>
          <p className={styles.subtitle}>Designed for speed, security, and developer productivity.</p>
        </div>
        <div className={styles.grid}>
          {features.map((feature, index) => (
            <div key={index} className={styles.card}>
              <div className={styles.icon}>{feature.icon}</div>
              <h3 className={styles.featureTitle}>{feature.title}</h3>
              <p className={styles.featureDescription}>{feature.description}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Features;
