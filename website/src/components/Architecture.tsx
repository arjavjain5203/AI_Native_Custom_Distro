import React from 'react';
import styles from '../styles/Architecture.module.css';

const layers = [
  {
    name: 'Interface Layer',
    items: ['AI Developer Terminal (CLI)', 'Natural Language Interface', 'API Client'],
    color: 'var(--terminal-blue)'
  },
  {
    name: 'Coordination Layer',
    items: ['Local FastAPI Daemon', 'Execution Engine', 'Approval Flow Manager'],
    color: 'var(--terminal-purple)'
  },
  {
    name: 'Agent System',
    items: ['Planner Agent', 'Executor Agent', 'Coding Agent', 'Analysis Agent'],
    color: 'var(--terminal-green)'
  },
  {
    name: 'Tool & Model Layer',
    items: ['Tool Registry', 'Ollama Client', 'Model Router', 'Hardware Detection'],
    color: 'var(--terminal-blue)'
  },
  {
    name: 'Memory Layer',
    items: ['SQLite Task History', 'FAISS Vector Store', 'Working Memory'],
    color: 'var(--terminal-purple)'
  },
  {
    name: 'Host OS',
    items: ['Arch Linux Kernel', 'Ollama Runtime', 'File System'],
    color: 'var(--text-secondary)'
  }
];

const Architecture: React.FC = () => {
  return (
    <section id="architecture" className={styles.architecture}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <h2 className={styles.title}>System Architecture</h2>
          <p className={styles.subtitle}>A multi-layered orchestration engine built for safety and reliability.</p>
        </div>
        <div className={styles.diagram}>
          {layers.map((layer, index) => (
            <div key={index} className={styles.layer} style={{ borderColor: layer.color }}>
              <div className={styles.layerName} style={{ backgroundColor: layer.color }}>{layer.name}</div>
              <div className={styles.layerItems}>
                {layer.items.map((item, i) => (
                  <span key={i} className={styles.item}>{item}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Architecture;
