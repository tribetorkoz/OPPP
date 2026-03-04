"use client";

import { useState } from "react";
import { Send, FileText, Clock, AlertTriangle, CheckCircle } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: {
    title: string;
    page?: number;
    score: number;
  }[];
  confidence?: number;
  freshnessWarning?: string;
}

const mockHistory: Message[] = [
  {
    id: "1",
    role: "user",
    content: "What are the main financial obligations in the Q4 contract?",
  },
  {
    id: "2",
    role: "assistant",
    content: "Based on the Q4 Financial Report, the main obligations include:\n\n1. **Payment Terms**: Net 30 days for all invoices\n2. **Revenue Recognition**: Revenue is recognized when services are rendered\n3. **Expense Categories**: Operating expenses ($2.4M), Capital expenditures ($800K)\n4. **Quarterly Targets**: Revenue target of $5.2M for Q4",
    sources: [
      { title: "Q4_Financial_Report.pdf", page: 7, score: 0.94 },
      { title: "Budget_2024.xlsx", page: 3, score: 0.89 },
    ],
    confidence: 0.94,
  },
];

export function QueryLabPage() {
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>(mockHistory);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: query,
    };

    setMessages((prev) => [...prev, userMessage]);
    setQuery("");
    setIsLoading(true);

    // Simulate API call
    setTimeout(() => {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "Based on the indexed documents, here's what I found regarding your query about the Q4 contract obligations. The information comes primarily from the financial reports and contract documents.\n\nFor specific details, please refer to the sources on the right panel.",
        sources: [
          { title: "Q4_Financial_Report.pdf", page: 7, score: 0.94 },
          { title: "Contract_Acme_2024.pdf", page: 3, score: 0.91 },
        ],
        confidence: 0.92,
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setIsLoading(false);
    }, 1500);
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Query Lab</h1>
        <p className="text-muted-foreground">
          Ask questions about your knowledge base
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Chat Interface */}
        <Card className="lg:col-span-2">
          <CardHeader className="border-b">
            <CardTitle>Chat</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="h-[500px] overflow-y-auto p-4 space-y-4">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex gap-3 ${
                    message.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {message.role === "assistant" && (
                    <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center flex-shrink-0">
                      <span className="text-white text-xs font-bold">AI</span>
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] rounded-lg p-4 ${
                      message.role === "user"
                        ? "bg-primary text-primary-foreground"
                        : "bg-muted"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{message.content}</p>
                    {message.confidence !== undefined && (
                      <div className="mt-3 flex items-center gap-2 text-xs">
                        <CheckCircle className="w-3 h-3" />
                        <span>Confidence: {Math.round(message.confidence * 100)}%</span>
                      </div>
                    )}
                    {message.freshnessWarning && (
                      <div className="mt-2 flex items-center gap-2 text-xs text-yellow-600">
                        <Clock className="w-3 h-3" />
                        <span>{message.freshnessWarning}</span>
                      </div>
                    )}
                  </div>
                  {message.role === "user" && (
                    <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center flex-shrink-0">
                      <span className="text-xs font-bold">You</span>
                    </div>
                  )}
                </div>
              ))}
              {isLoading && (
                <div className="flex gap-3">
                  <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center">
                    <span className="text-white text-xs font-bold">AI</span>
                  </div>
                  <div className="bg-muted rounded-lg p-4">
                    <div className="flex gap-1">
                      <span className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce" />
                      <span className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce [animation-delay:0.1s]" />
                      <span className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce [animation-delay:0.2s]" />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Input */}
            <form onSubmit={handleSubmit} className="p-4 border-t">
              <div className="flex gap-2">
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Ask a question about your documents..."
                  className="flex-1"
                />
                <Button type="submit" disabled={isLoading || !query.trim()}>
                  <Send className="w-4 h-4" />
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Sources Panel */}
        <Card>
          <CardHeader className="border-b">
            <CardTitle>Sources</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-3">
            {messages
              .filter((m) => m.sources)
              .slice(-1)
              .map((message) =>
                message.sources?.map((source, i) => (
                  <div
                    key={i}
                    className="p-3 rounded-lg border bg-card hover:bg-muted/50 transition-colors cursor-pointer"
                  >
                    <div className="flex items-start gap-2">
                      <FileText className="w-4 h-4 mt-0.5 text-muted-foreground" />
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-sm truncate">
                          {source.title}
                        </p>
                        {source.page && (
                          <p className="text-xs text-muted-foreground">
                            Page {source.page}
                          </p>
                        )}
                      </div>
                      <span className="text-xs font-medium text-green-600">
                        {Math.round(source.score * 100)}%
                      </span>
                    </div>
                  </div>
                ))
              )}
            {messages.filter((m) => m.sources).length === 0 && (
              <p className="text-sm text-muted-foreground text-center py-8">
                Ask a question to see sources
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
