import React from 'react';
import { Terminal } from 'lucide-react';
import styles from '../styles/Header.module.css';

const Header: React.FC = () => {
  return (
    <header className={styles.header}>
      <div className={`container ${styles.headerContainer}`}>
        <div className={styles.logo}>
          <Terminal className={styles.logoIcon} />
          <span>AI-Native OS</span>
        </div>
        <nav className={styles.nav}>
          <ul>
            <li><a href="#features">Features</a></li>
            <li><a href="#architecture">Architecture</a></li>
            <li><a href="#use-cases">Use Cases</a></li>
            <li><a href="#faq">FAQ</a></li>
            <li><a href="https://github.com/arjavjain5203/AI_Native_Custom_Distro" target="_blank" rel="noopener noreferrer" className={styles.githubLink}>GitHub</a></li>
          </ul>
        </nav>
      </div>
    </header>
  );
};

export default Header;
