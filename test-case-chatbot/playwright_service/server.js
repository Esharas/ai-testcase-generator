
const express = require('express');
const { execFile } = require('child_process');
const path = require('path');
const crypto = require('crypto');
const dotenv = require('dotenv');
const dns = require('dns').promises;
const ipaddr = require('ipaddr.js');
const net = require('net');

dotenv.config({
  path: path.resolve(__dirname, '..', '.env')
});
const app = express();
const PORT = 3001;

app.use(express.json({ limit: '1mb' }));

// Authenticate internal execution requests
function authenticateService(req, res, next) {
  const expectedToken = process.env.PLAYWRIGHT_SERVICE_TOKEN;
  const providedToken = req.get('X-Playwright-Token') || '';

  if (!expectedToken || !providedToken) {
    return res.status(401).json({
      status: 'error',
      message: 'Unauthorised Playwright service request.'
    });
  }

  const expected = Buffer.from(expectedToken);
  const provided = Buffer.from(providedToken);

  if (
    expected.length !== provided.length ||
    !crypto.timingSafeEqual(expected, provided)
  ) {
    return res.status(401).json({
      status: 'error',
      message: 'Unauthorised Playwright service request.'
    });
  }

  next();
}

// --------------------------------------------------
// TARGET APPLICATION URL VALIDATION
// --------------------------------------------------

async function validateTargetUrl(targetUrl) {
  let parsedUrl;

  try {
    parsedUrl = new URL(targetUrl);
  } catch {
    throw new Error('Invalid application URL.');
  }

  if (!['http:', 'https:'].includes(parsedUrl.protocol)) {
    throw new Error('Only HTTP and HTTPS URLs are supported.');
  }

  if (parsedUrl.username || parsedUrl.password) {
    throw new Error('URLs containing credentials are not allowed.');
  }

  const hostname = parsedUrl.hostname
    .replace(/^\[|\]$/g, '')
    .toLowerCase();

  if (
    hostname === 'localhost' ||
    hostname.endsWith('.localhost') ||
    hostname.endsWith('.local')
  ) {
    throw new Error('Local network addresses are not allowed.');
  }

  let addresses = [];

  if (net.isIP(hostname)) {
    addresses = [{ address: hostname }];
  } else {
    try {
      addresses = await dns.lookup(hostname, {
        all: true,
        verbatim: true
      });
    } catch {
      throw new Error('Application hostname could not be resolved.');
    }
  }

  if (!addresses.length) {
    throw new Error('No valid IP address found.');
  }

  for (const item of addresses) {
    let address;

    try {
      address = ipaddr.parse(item.address);
    } catch {
      throw new Error('Invalid application IP address.');
    }

    if (address.range() !== 'unicast') {
      throw new Error(
        'Private or restricted network addresses are not allowed.'
      );
    }
  }

  return {
    valid: true,
    url: parsedUrl.origin,
    hostname: hostname
  };
}

// Health check
app.get('/health', (req, res) => {
  res.json({
    status: 'success',
    service: 'Playwright Automation Service',
    playwright: 'available'
  });
});

// --------------------------------------------------
// VALIDATE TARGET APPLICATION
// --------------------------------------------------

app.post(
  '/validate-target',
  authenticateService,
  async (req, res) => {

    try {
      const { target_url } = req.body;

      if (
        typeof target_url !== 'string' ||
        !target_url.trim()
      ) {
        return res.status(400).json({
          status: 'error',
          message: 'Target application URL is required.'
        });
      }

      const result = await validateTargetUrl(
        target_url.trim()
      );

      return res.json({
        status: 'success',
        message: 'Target application URL is valid.',
        target: result
      });

    } catch (error) {
      return res.status(400).json({
        status: 'error',
        message: error.message
      });
    }
  }
);

// Execute a controlled sample Playwright test
app.post(
  '/run-sample-test',
  authenticateService,
  (req, res) => {
  const testFile = path.join(
    __dirname,
    'tests',
    'example.spec.js'
  );

  execFile(
    path.join(__dirname, 'node_modules', '.bin', 'playwright'),
    ['test', testFile, '--reporter=json'],
    {
      cwd: __dirname,
      timeout: 60000
    },
    (error, stdout, stderr) => {
      let report = null;

      try {
        report = JSON.parse(stdout);
      } catch {
        report = null;
      }

      res.json({
        status: error ? 'failed' : 'success',
        exit_code: error ? error.code : 0,
        report: report,
        output: stdout,
        error: stderr || (error ? error.message : null)
      });
    }
  );
});

app.listen(PORT, '127.0.0.1', () => {
  console.log(
    `Playwright service running at http://127.0.0.1:${PORT}`
  );
});
