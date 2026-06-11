import React from 'react';
import { Terminal, Heart } from 'lucide-react';
import styles from '../styles/Footer.module.css';

const Footer: React.FC = () => {
  return (
    <footer className={styles.footer}>
      <div className="container">
        <div className={styles.top}>
          <div className={styles.brand}>
            <div className={styles.logo}>
              <Terminal className={styles.logoIcon} />
              <span>AI-Native OS</span>
            </div>
            <p className={styles.tagline}>
              Local-first AI orchestration for the modern developer.
            </p>
          </div>
          <div className={styles.links}>
            <div className={styles.linkGroup}>
              <h4>Project</h4>
              <ul>
                <li><a href="#features">Features</a></li>
                <li><a href="#architecture">Architecture</a></li>
                <li><a href="#faq">FAQ</a></li>
              </ul>
            </div>
            <div className={styles.linkGroup}>
              <h4>Community</h4>
              <ul>
                <li><a href="https://github.com/arjavjain5203/AI_Native_Custom_Distro" target="_blank" rel="noopener noreferrer">GitHub</a></li>
                <li><a href="https://github.com/arjavjain5203/AI_Native_Custom_Distro/issues" target="_blank" rel="noopener noreferrer">Issues</a></li>
                <li><a href="https://github.com/arjavjain5203/AI_Native_Custom_Distro/blob/main/CONTRIBUTING.md" target="_blank" rel="noopener noreferrer">Contribute</a></li>
              </ul>
            </div>
          </div>
        </div>
        <div className={styles.bottom}>
          <p>© {new Date().getFullYear()} AI-Native Developer OS. MIT Licensed.</p>
          <div className={styles.madeBy}>
            Built with <Heart size={14} className={styles.heart} /> for the developer community.
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
