// Fields the applicant fills in, by step. The server only saves fields on its allowlist.

const BLOOD_GROUPS = ['', 'A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-']

export function getApplicantFields(application) {
  const options = application.options || {}
  const personal = [
    { name: 'first_name', label: 'First Name', required: true },
    { name: 'middle_name', label: 'Middle Name' },
    { name: 'last_name', label: 'Last Name' },
    {
      name: 'date_of_birth',
      label: 'Date of Birth',
      type: 'date',
      required: true,
    },
    {
      name: 'gender',
      label: 'Gender',
      type: 'select',
      options: ['', ...(options.gender || [])],
    },
    {
      name: 'blood_group',
      label: 'Blood Group',
      type: 'select',
      options: BLOOD_GROUPS,
    },
    { name: 'student_mobile_number', label: 'Mobile Number' },
    { name: 'nationality', label: 'Nationality' },
  ]
  if (application.courses?.length) {
    personal.push({
      name: 'course',
      label: 'Course',
      type: 'select',
      options: ['', ...application.courses],
      required: true,
    })
  }

  return {
    personal,
    address: [
      { name: 'address_line_1', label: 'Address Line 1' },
      { name: 'address_line_2', label: 'Address Line 2' },
      { name: 'city', label: 'City' },
      { name: 'state', label: 'State' },
      { name: 'pincode', label: 'Postal Code' },
      {
        name: 'country',
        label: 'Country',
        type: 'select',
        options: ['', ...(options.country || [])],
      },
    ],
  }
}
