function doPost(e) {
  // 1. Parse the incoming JSON data from your Python Agent
  var data = JSON.parse(e.postData.contents);
  var intent = data.intent;
  
  var result = {};

  if (intent === "schedule") {
    // 2. Create the Event
    var calendar = CalendarApp.getDefaultCalendar();
    var startTime = new Date(data.start_time);
    var endTime = new Date(startTime.getTime() + (30 * 60 * 1000)); // Default 30 min duration
    
    var event = calendar.createEvent(data.summary, startTime, endTime);
    
    result = {
      "status": "success",
      "message": "Event created!",
      "link": event.getId() // In real app, you can fetch event.getGuestList()
    };
  } else {
    result = {"status": "ignored"};
  }

  // 3. Return JSON back to Python
  return ContentService.createTextOutput(JSON.stringify(result))
    .setMimeType(ContentService.MimeType.JSON);
}
