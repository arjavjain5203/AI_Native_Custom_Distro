import Header from './components/Header';
import Hero from './components/Hero';
import Features from './components/Features';
import Workflow from './components/Workflow';
import Architecture from './components/Architecture';
import UseCases from './components/UseCases';
import FAQ from './components/FAQ';
import Footer from './components/Footer';
import './styles/global.css';

function App() {
  return (
    <div className="app">
      <Header />
      <main>
        <Hero />
        <Features />
        <Workflow />
        <Architecture />
        <UseCases />
        <FAQ />
      </main>
      <Footer />
    </div>
  );
}

export default App;
