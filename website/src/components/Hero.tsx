import React from 'react';
import { ChevronRight, ExternalLink } from 'lucide-react';
import styles from '../styles/Hero.module.css';

const Hero: React.FC = () => {
  return (
    <section className={styles.hero}>
      <div className={`container ${styles.heroContainer}`}>
        <div className={styles.content}>
          <h1 className={styles.title}>
            The Operating System for the <span className={styles.gradientText}>AI-Native Era</span>
          </h1>
          <p className={styles.subtitle}>
            An Arch Linux-based developer platform with an always-on local AI daemon. 
            Automate your workflow using natural language—100% private, 100% local.
          </p>
          <div className={styles.actions}>
            <a href="#install" className={styles.primaryButton}>
              Get Started <ChevronRight size={18} />
            </a>
            <a href="https://github.com/arjavjain5203/AI_Native_Custom_Distro" className={styles.secondaryButton}>
              <ExternalLink size={18} /> View Source
            </a>
          </div>
        </div>
        <div className={styles.terminal}>
          <div className={styles.terminalHeader}>
            <div className={styles.dots}>
              <span></span>
              <span></span>
              <span></span>
            </div>
            <div className={styles.terminalTitle}>ai-os — bash</div>
          </div>
          <div className={styles.terminalBody}>
            <div className={styles.line}>
              <span className={styles.prompt}>$</span> ai-os "create a fastapi project with a health endpoint"
            </div>
            <div className={styles.output}>
              <span className={styles.success}>✓</span> Classification: planning (98% confidence)
            </div>
            <div className={styles.output}>
              <span className={styles.info}>ℹ</span> Generating execution plan...
            </div>
            <div className={styles.output}>
              1. Create directory structure
            </div>
            <div className={styles.output}>
              2. Generate main.py with health endpoint
            </div>
            <div className={styles.output}>
              3. Initialize git repository
            </div>
            <div className={styles.line}>
              <span className={styles.prompt}>Approve plan? [Y/n]</span> <span className={styles.cursor}>█</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};

export default Hero;
