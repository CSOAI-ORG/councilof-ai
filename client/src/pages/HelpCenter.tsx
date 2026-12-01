import { useEffect } from "react";
import { useState } from 'react';
import { Helmet } from 'react-helmet-async';
import { motion } from 'framer-motion';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Search, ChevronDown, MessageCircle, Mail, BookOpen, AlertCircle, CheckCircle } from 'lucide-react';
import WatchdogHelpRoutes from '@/components/WatchdogHelpRoutes';

export default function HelpCenter() {
  useEffect(() => { document.title = "CSOAI Help Center — Support, Guides & Answers"; }, []);
  const [searchQuery, setSearchQuery] = useState('');
  const [expandedFAQ, setExpandedFAQ] = useState<number | null>(null);

  const fadeInUp = {
    initial: { opacity: 0, y: 20 },
    whileInView: { opacity: 1, y: 0 },
    transition: { duration: 0.6 },
  };

  const helpCategories = [
    {
      title: 'Getting Started',
      icon: BookOpen,
      description: 'Learn the basics and get up and running',
      articles: [
        { title: 'Creating Your Account', href: '#' },
        { title: 'Setting Up Your Profile', href: '#' },
        { title: 'Understanding the Dashboard', href: '#' },
      ],
    },
    {
      title: 'Academy & signed records',
      icon: CheckCircle,
      description: 'Training produces a signed record, not a certificate',
      articles: [
        { title: 'How to Enroll in Courses', href: '/academy' },
        { title: 'Preparing for an academy assessment', href: '/academy' },
        { title: 'Understanding a signed record', href: '/gspc-verify' },
      ],
    },
    {
      title: 'AI concerns and public evidence',
      icon: AlertCircle,
      description: 'Support boundaries and independent reporting routes',
      articles: [
        { title: 'Find appropriate help for an AI concern', href: '#ai-concern-help' },
        { title: 'Ask about public Council evidence', href: '/contact/' },
        { title: 'Challenge a Council record', href: '/complaints/' },
      ],
    },
    {
      title: 'Compliance & Frameworks',
      icon: BookOpen,
      description: 'Learn about compliance frameworks and assessments',
      articles: [
        { title: 'Understanding SOAI-PDCA', href: '#' },
        { title: 'EU AI Act Compliance', href: '#' },
        { title: 'Running a Compliance Assessment', href: '#' },
      ],
    },
  ];

  const faqs = [
    {
      question: 'How do I get started with CSOAI?',
      answer: 'Create an account, complete your profile, and explore the training courses. You can start with our Getting Started course to understand the platform.',
    },
    {
      question: 'Does academy training certify a system?',
      answer: 'No. Academy assessments produce a signed record that a person completed training. Council of AI measures; it does not certify systems or issue conformity marks.',
    },
    {
      question: 'How can I become a Watchdog Analyst?',
      answer: 'Academy training does not appoint an analyst or authorize case work. A role needs separately recorded human acceptance, scope and authority. A staffed Council incident-review service is not established by completing training.',
    },
    {
      question: 'What are the different compliance frameworks?',
      answer: 'We support EU AI Act, NIST AI RMF, China TC260, and our proprietary SOAI-PDCA framework. Each has different requirements and assessment criteria.',
    },
    {
      question: 'How do I report an AI safety incident?',
      answer: 'This page does not offer a verified Council incident-intake service. Use the public help routes below to find an appropriate independent or official channel, and check its remit before sharing information. Do not send confidential allegations, credentials, personal records or identifying material to Council AI staff.',
    },
    {
      question: 'What information should I share in a Council enquiry?',
      answer: 'Keep enquiries to public evidence. Do not send credentials, personal records or confidential allegations through these public routes. For sensitive disclosures, use an appropriate independent or official channel directly.',
    },
  ];

  const contactMethods = [
    {
      icon: Mail,
      title: 'Public evidence enquiry',
      description: 'Use the existing contact route to request a human response about published Council evidence.',
      link: '/contact/',
    },
    {
      icon: MessageCircle,
      title: 'Challenge a Council record',
      description: 'Use the published complaints process. Independent appeals capacity is not established.',
      link: '/complaints/',
    },
    {
      icon: BookOpen,
      title: 'Help with an AI concern',
      description: 'Find an appropriate independent or official channel and check its remit.',
      link: '#ai-concern-help',
    },
  ];

  const helpFaqSchema = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map((faq) => ({
      '@type': 'Question',
      name: faq.question,
      acceptedAnswer: { '@type': 'Answer', text: faq.answer },
    })),
  };

  return (
    <div className="w-full bg-white">
      {/* Hero Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-gradient-to-br from-green-50 to-white">
        <div className="max-w-4xl mx-auto text-center">
          <motion.div {...fadeInUp}>
            <h1 className="text-4xl md:text-4xl font-bold mb-6 text-gray-900">
              How Can We Help?
            </h1>
            <p className="text-xl text-gray-600 mb-8">
              Find answers to common questions and get support for your CSOAI journey.
            </p>
            <div className="relative max-w-2xl mx-auto">
              <Search className="absolute left-4 top-4 h-5 w-5 text-gray-400" />
              <input
                type="text"
                aria-label="Search help articles" placeholder="Search for help..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-12 pr-4 py-3 rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-green-500"
              />
            </div>
          </motion.div>
        </div>
      </section>

      {/* Help Categories */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="max-w-6xl mx-auto">
          <motion.h2 {...fadeInUp} className="text-3xl font-bold mb-12 text-center text-gray-900">
            Browse by Category
          </motion.h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            {helpCategories.map((category, index) => (
              <motion.div
                key={category.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: index * 0.1 }}
              >
                <Card className="h-full hover:shadow-lg transition-shadow">
                  <div className="p-6">
                    <div className="flex items-start space-x-4 mb-4">
                      <div className="bg-green-100 p-3 rounded-lg">
                        <category.icon className="h-6 w-6 text-green-600" />
                      </div>
                      <div>
                        <h3 className="text-xl font-bold text-gray-900">{category.title}</h3>
                        <p className="text-sm text-gray-600">{category.description}</p>
                      </div>
                    </div>
                    <ul className="space-y-2">
                      {category.articles.map((article) => (
                        <li key={article.title}>
                          <a
                            href={article.href}
                            className="text-green-600 hover:text-green-700 text-sm font-medium"
                          >
                            → {article.title}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                </Card>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQs */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-gray-50">
        <div className="max-w-4xl mx-auto">
          <motion.h2 {...fadeInUp} className="text-3xl font-bold mb-12 text-center text-gray-900">
            Frequently Asked Questions
          </motion.h2>
          <div className="space-y-4">
            {faqs.map((faq, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 10 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: index * 0.05 }}
              >
                <Card
                  className="cursor-pointer hover:shadow-md transition-shadow"
                  onClick={() => setExpandedFAQ(expandedFAQ === index ? null : index)}
                >
                  <div className="p-6">
                    <div className="flex items-center justify-between">
                      <h3 className="text-lg font-semibold text-gray-900">{faq.question}</h3>
                      <ChevronDown
                        className={`h-5 w-5 text-gray-600 transition-transform ${
                          expandedFAQ === index ? 'transform rotate-180' : ''
                        }`}
                      />
                    </div>
                    {expandedFAQ === index && (
                      <p className="mt-4 text-gray-600">{faq.answer}</p>
                    )}
                  </div>
                </Card>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      <div id="ai-concern-help" className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <WatchdogHelpRoutes />
      </div>

      {/* Contact Support */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="max-w-4xl mx-auto">
          <motion.h2 {...fadeInUp} className="text-3xl font-bold mb-12 text-center text-gray-900">
            Still Need Help?
          </motion.h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {contactMethods.map((method, index) => (
              <motion.a
                key={method.title}
                href={method.link}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: index * 0.1 }}
              >
                <Card className="h-full hover:shadow-lg transition-shadow p-6 text-center">
                  <div className="bg-green-100 w-12 h-12 rounded-lg flex items-center justify-center mx-auto mb-4">
                    <method.icon className="h-6 w-6 text-green-600" />
                  </div>
                  <h3 className="text-lg font-bold text-gray-900 mb-2">{method.title}</h3>
                  <p className="text-gray-600">{method.description}</p>
                </Card>
              </motion.a>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-green-600">
        <div className="max-w-4xl mx-auto text-center">
          <motion.div {...fadeInUp}>
            <h2 className="text-3xl md:text-4xl font-bold mb-6 text-white">
              Can't Find What You're Looking For?
            </h2>
            <p className="text-xl text-green-100 mb-8">
              Use the published contact route for questions about public Council evidence.
            </p>
            <a href="/contact" className="bg-white text-green-600 hover:bg-gray-100">
              Open the contact route
            </a>
          </motion.div>
        </div>
      </section>
    </div>
  );
}
