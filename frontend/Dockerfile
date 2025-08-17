FROM node:18-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy application code
COPY . .

# Create shared directory for models
RUN mkdir -p /app/shared

# Expose port
EXPOSE 4200

# Start development server
CMD ["npm", "start"]