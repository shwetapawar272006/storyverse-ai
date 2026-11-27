import { BrowserRouter, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import BranchExplorer from './pages/BranchExplorer';
import CreateStory from './pages/CreateStory';
import Landing from './pages/Landing';
import Library from './pages/Library';
import MemoryExplorer from './pages/MemoryExplorer';
import StoryReader from './pages/StoryReader';

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/create" element={<CreateStory />} />
          <Route path="/library" element={<Library />} />
          <Route path="/story/:id" element={<StoryReader />} />
          <Route path="/story/:id/memory" element={<MemoryExplorer />} />
          <Route path="/story/:id/branches" element={<BranchExplorer />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
