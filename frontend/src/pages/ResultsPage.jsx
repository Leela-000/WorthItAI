
import { Link, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Award,
  BarChart3,
  BookOpen,
  Compass,
  ExternalLink,
  Globe,
  Layers,
  Lightbulb,
  RefreshCw,
  Rocket,
  Search,
  ShieldAlert,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react'

import { useIdea } from '../data/IdeaContext'
import {
  runMarketOpportunity,
  runCompetitorAnalysis,
  generateMVPRecommendations,
  generateGTMStrategy,
  runSwotRiskAnalysis,
} from '../Services/api'

import MarketOpportunitySection from '../components/MarketOpportunitySection'
import CompetitorAnalysisSection from '../components/CompetitorAnalysisSection'
import MVPRecommendationSection from '../components/MVPRecommendationSection'
import GoToMarketSection from '../components/GoToMarketSection'
import SwotRiskSection from '../components/SwotRiskSection'
